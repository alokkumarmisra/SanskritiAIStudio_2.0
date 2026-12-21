from __future__ import annotations
import json, os, shutil, subprocess, uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from enum import Enum
from pathlib import Path
from typing import Any
import httpx, psutil
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(os.getenv('SANSKRITI_DATA_ROOT', str(Path.home() / 'SanskritiData'))).expanduser().resolve()
(ROOT / 'database').mkdir(parents=True, exist_ok=True)
(ROOT / 'projects').mkdir(parents=True, exist_ok=True)
DB_URL = os.getenv('SANSKRITI_DATABASE_URL', f"sqlite:///{(ROOT / 'database' / 'studio.db').as_posix()}")
engine = create_engine(DB_URL, connect_args={'check_same_thread': False} if DB_URL.startswith('sqlite') else {}, future=True)
if DB_URL.startswith('sqlite'):
    from sqlalchemy import event
    @event.listens_for(engine, 'connect')
    def sqlite_setup(dbapi_connection, _):
        cur = dbapi_connection.cursor(); cur.execute('PRAGMA foreign_keys=ON'); cur.execute('PRAGMA journal_mode=WAL'); cur.close()
Session = sessionmaker(engine, expire_on_commit=False)
class Base(DeclarativeBase): pass
class ProjectStatus(str, Enum):
    DRAFT='DRAFT'; INTAKE='INTAKE'; ANALYSIS='ANALYSIS'; PLANNING='PLANNING'; REVIEW='REVIEW'; APPROVED='APPROVED'; PRODUCTION='PRODUCTION'; QUALITY_CHECK='QUALITY_CHECK'; POST_PRODUCTION='POST_PRODUCTION'; COMPLETED='COMPLETED'; PAUSED='PAUSED'; FAILED='FAILED'; ARCHIVED='ARCHIVED'
class ProductionType(str, Enum): STORY_FILM='STORY_FILM'; MUSIC_VIDEO='MUSIC_VIDEO'; ANIMATION='ANIMATION'; DOCUMENTARY='DOCUMENTARY'; CREATIVE='CREATIVE'
class JobStatus(str, Enum): PENDING='PENDING'; WAITING_DEPENDENCY='WAITING_DEPENDENCY'; RESOURCE_CHECK='RESOURCE_CHECK'; RUNNING='RUNNING'; COMPLETED='COMPLETED'; FAILED='FAILED'; CANCELLED='CANCELLED'; PAUSED='PAUSED'; NEEDS_REVIEW='NEEDS_REVIEW'
def now(): return datetime.now(timezone.utc)
class Project(Base):
    __tablename__='projects'
    id: Mapped[str]=mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4()))
    project_name: Mapped[str]=mapped_column(String(200)); description: Mapped[str]=mapped_column(Text, default='')
    production_type: Mapped[str]=mapped_column(String(32)); operating_mode: Mapped[str]=mapped_column(String(20), default='BEGINNER')
    language: Mapped[str]=mapped_column(String(80), default='English'); target_audience: Mapped[str]=mapped_column(String(160), default='General')
    aspect_ratio: Mapped[str]=mapped_column(String(20), default='16:9'); target_resolution: Mapped[str]=mapped_column(String(20), default='1920x1080')
    target_duration: Mapped[str]=mapped_column(String(40), default=''); visual_style: Mapped[str]=mapped_column(String(200), default='')
    project_status: Mapped[str]=mapped_column(String(30), default='DRAFT'); storage_path: Mapped[str]=mapped_column(Text)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now); updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now, onupdate=now); archived_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
class Setting(Base):
    __tablename__='app_settings'; key: Mapped[str]=mapped_column(String(120), primary_key=True); value: Mapped[str]=mapped_column(Text)
class Provider(Base):
    __tablename__='ai_providers'; id: Mapped[str]=mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4())); provider_key: Mapped[str]=mapped_column(String(40), unique=True); base_url: Mapped[str]=mapped_column(String(300), default=''); enabled: Mapped[bool]=mapped_column(Boolean, default=True); capabilities: Mapped[str]=mapped_column(Text, default='[]')
class Job(Base):
    __tablename__='generation_jobs'
    id: Mapped[str]=mapped_column(String(36), primary_key=True, default=lambda:str(uuid.uuid4())); project_id: Mapped[str|None]=mapped_column(ForeignKey('projects.id'), nullable=True)
    job_type: Mapped[str]=mapped_column(String(100)); status: Mapped[str]=mapped_column(String(30), default='PENDING'); priority: Mapped[int]=mapped_column(Integer, default=0)
    input_payload: Mapped[str]=mapped_column(Text, default='{}'); output_payload: Mapped[str]=mapped_column(Text, default='{}'); resource_type: Mapped[str]=mapped_column(String(30), default='CPU'); progress: Mapped[int]=mapped_column(Integer, default=0)
    error_message: Mapped[str]=mapped_column(Text, default=''); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=now); started_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True); completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
class Dependency(Base):
    __tablename__='job_dependencies'; job_id: Mapped[str]=mapped_column(ForeignKey('generation_jobs.id'), primary_key=True); depends_on_job_id: Mapped[str]=mapped_column(ForeignKey('generation_jobs.id'), primary_key=True)

def initialize_runtime():
    with Session.begin() as s:
        defaults=[('lm_studio','http://localhost:1234',['TEXT_GENERATION','STRUCTURED_OUTPUT']),('comfyui','http://localhost:8188',['IMAGE_GENERATION']),('whisperx','',['AUDIO_TRANSCRIPTION','WORD_ALIGNMENT']),('ffmpeg','',['VIDEO_PROCESSING'])]
        for key,url,caps in defaults:
            if not s.scalar(select(Provider).where(Provider.provider_key==key)):
                s.add(Provider(provider_key=key,base_url=url,capabilities=json.dumps(caps)))
    try:
        from app.creative_intelligence import AnalysisSession
        with Session.begin() as s:
            for row in s.scalars(select(AnalysisSession).where(AnalysisSession.status=='RUNNING')):
                row.status='INTERRUPTED';row.error_message='Application restarted before analysis completed.';row.completed_at=now()
    except Exception:
        pass
    try:
        from app.asset_intelligence import _recover_and_start_worker
        _recover_and_start_worker()
    except Exception:
        pass

@asynccontextmanager
async def lifespan(application):
    initialize_runtime()
    yield
app=FastAPI(title='Sanskriti AI Studio API',version='1.0.0',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://127.0.0.1:5173','http://localhost:5173'],allow_methods=['*'],allow_headers=['*'])

def dump(x): return {c.name: (getattr(x,c.name).isoformat() if isinstance(getattr(x,c.name),datetime) else getattr(x,c.name)) for c in x.__table__.columns}
def provider_health(p):
    key=p.provider_key; result={'id':p.id,'provider_id':key,'configured':bool(p.enabled),'available':False,'capabilities':json.loads(p.capabilities),'details':''}
    try:
        if key=='lm_studio':
            r=httpx.get(p.base_url+'/v1/models',timeout=2); r.raise_for_status(); result.update(available=True,details='Local service responded',models=[m.get('id') for m in r.json().get('data',[])])
        elif key=='comfyui':
            r=httpx.get(p.base_url+'/system_stats',timeout=2); r.raise_for_status(); result.update(available=True,details='Local service responded',system=r.json().get('system',{}))
        elif key=='whisperx':
            exe=shutil.which('whisperx'); ff=shutil.which('ffmpeg'); result.update(available=bool(exe and ff),details=f"WhisperX: {'found' if exe else 'unavailable'}; FFmpeg: {'found' if ff else 'unavailable'}")
        else:
            exe=shutil.which('ffmpeg'); result.update(available=bool(exe),details=(subprocess.run([exe,'-version'],capture_output=True,text=True,timeout=3).stdout.splitlines()[0] if exe else 'FFmpeg executable unavailable'))
    except Exception as e: result['details']=str(e)
    return result
@app.get('/api/v1/health')
def health(): return {'status':'ok','database':'connected'}
@app.get('/api/v1/system/info')
def info(): return {'platform':os.name,'python':__import__('sys').version.split()[0],'storage_root':str(ROOT)}
def gpu():
    try:
        r=subprocess.run(['nvidia-smi','--query-gpu=name,utilization.gpu,memory.total,memory.used,memory.free','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=3,check=True)
        a=[v.strip() for v in r.stdout.splitlines()[0].split(',')]; return {'status':'available','name':a[0],'utilization_percent':int(a[1]),'memory_total_mib':int(a[2]),'memory_used_mib':int(a[3]),'memory_free_mib':int(a[4])}
    except Exception as e: return {'status':'unavailable','reason':str(e)}
@app.get('/api/v1/system/resources')
def resources():
    disk=shutil.disk_usage(ROOT); vm=psutil.virtual_memory(); return {'cpu_percent':psutil.cpu_percent(interval=.1),'ram_total_bytes':vm.total,'ram_available_bytes':vm.available,'ram_percent':vm.percent,'disk_total_bytes':disk.total,'disk_free_bytes':disk.free,'gpu':gpu(),'active_jobs':0}
@app.get('/api/v1/settings')
def get_settings():
    with Session() as s: return {x.key:json.loads(x.value) for x in s.scalars(select(Setting))}
@app.put('/api/v1/settings')
def put_settings(data:dict[str,Any]):
    with Session.begin() as s:
        for k,v in data.items():
            row=s.get(Setting,k); (setattr(row,'value',json.dumps(v)) if row else s.add(Setting(key=k,value=json.dumps(v))))
    return get_settings()
@app.get('/api/v1/projects')
def projects(include_archived:bool=False):
    with Session() as s: return [dump(p) for p in s.scalars(select(Project).where(Project.archived_at.is_not(None) if include_archived else Project.archived_at.is_(None)).order_by(Project.updated_at.desc()))]
class ProjectInput(BaseModel):
    project_name:str=Field(min_length=1,max_length=200); description:str=''; production_type:ProductionType; operating_mode:str='BEGINNER'; language:str='English'; target_audience:str='General'; aspect_ratio:str='16:9'; target_resolution:str='1920x1080'; target_duration:str=''; visual_style:str=''; project_status:ProjectStatus=ProjectStatus.DRAFT
@app.post('/api/v1/projects')
def create_project(data:ProjectInput):
    pid=str(uuid.uuid4()); path=(ROOT/'projects'/pid).resolve()
    if ROOT not in path.parents: raise HTTPException(400,'Unsafe storage path')
    for sub in ['source','analysis','assets','characters','locations','audio','images','videos','renders','exports','manifests']: (path/sub).mkdir(parents=True,exist_ok=True)
    with Session.begin() as s:
        p=Project(id=pid,**data.model_dump(exclude={'project_status'}),project_status=data.project_status.value,storage_path=str(path)); s.add(p)
    with Session() as s:return dump(s.get(Project,pid))
@app.get('/api/v1/projects/{project_id}')
def get_project(project_id:str):
    with Session() as s:
        p=s.get(Project,project_id)
        if not p: raise HTTPException(404,'Project not found')
        return dump(p)
@app.put('/api/v1/projects/{project_id}')
def update_project(project_id:str,data:dict[str,Any]):
    allowed=set(ProjectInput.model_fields)|{'archived_at'}
    with Session.begin() as s:
        p=s.get(Project,project_id)
        if not p: raise HTTPException(404,'Project not found')
        if 'production_type' in data: data['production_type']=ProductionType(data['production_type']).value
        if 'project_status' in data: data['project_status']=ProjectStatus(data['project_status']).value; p.archived_at=now() if data['project_status']=='ARCHIVED' else None
        for k,v in data.items():
            if k in allowed and k!='archived_at': setattr(p,k,v)
    return get_project(project_id)
@app.delete('/api/v1/projects/{project_id}')
def archive_project(project_id:str): return update_project(project_id,{'project_status':'ARCHIVED'})
@app.get('/api/v1/providers')
def providers():
    with Session() as s:return [dump(p) for p in s.scalars(select(Provider))]
@app.get('/api/v1/providers/health')
def providers_health():
    with Session() as s:return [provider_health(p) for p in s.scalars(select(Provider))]
@app.post('/api/v1/providers/{provider_id}/test')
def test_provider(provider_id:str):
    with Session() as s:p=s.scalar(select(Provider).where((Provider.id==provider_id)|(Provider.provider_key==provider_id)))
    if not p: raise HTTPException(404,'Provider not found')
    return provider_health(p)
@app.get('/api/v1/jobs')
def jobs():
    with Session() as s:return [dump(j) for j in s.scalars(select(Job).order_by(Job.priority.desc(),Job.created_at.desc()))]
class JobInput(BaseModel): project_id:str|None=None; job_type:str=Field(min_length=1,max_length=100); priority:int=0; input_payload:dict[str,Any]={}; resource_type:str='CPU'
@app.post('/api/v1/jobs')
def create_job(data:JobInput):
    with Session.begin() as s:
        if data.project_id and not s.get(Project,data.project_id): raise HTTPException(404,'Project not found')
        j=Job(project_id=data.project_id,job_type=data.job_type,priority=data.priority,input_payload=json.dumps(data.input_payload),resource_type=data.resource_type); s.add(j)
    with Session() as s:return dump(s.get(Job,j.id))
@app.get('/api/v1/jobs/{job_id}')
def get_job(job_id:str):
    with Session() as s:
        j=s.get(Job,job_id)
        if not j:raise HTTPException(404,'Job not found')
        return dump(j)
@app.post('/api/v1/jobs/{job_id}/cancel')
def cancel_job(job_id:str):
    with Session.begin() as s:
        j=s.get(Job,job_id)
        if not j:raise HTTPException(404,'Job not found')
        if j.status in ('PENDING','WAITING_DEPENDENCY','RESOURCE_CHECK','PAUSED'):j.status='CANCELLED';j.completed_at=now()
    return get_job(job_id)
@app.websocket('/ws/v1/system')
async def system_ws(ws:WebSocket):
    await ws.accept()
    try:
        while True: await ws.send_json(resources()); await __import__('asyncio').sleep(3)
    except WebSocketDisconnect: pass
@app.websocket('/ws/v1/jobs')
async def jobs_ws(ws:WebSocket):
    await ws.accept()
    try:
        while True:
            with Session() as s: data=[dump(j) for j in s.scalars(select(Job).order_by(Job.created_at.desc()).limit(50))]
            await ws.send_json(data); await __import__('asyncio').sleep(2)
    except WebSocketDisconnect: pass

_registered_router_names=set()
def include_router_once(module_name, router):
    if module_name not in _registered_router_names:
        app.include_router(router)
        _registered_router_names.add(module_name)
from app import source_intake
if hasattr(source_intake,'router'):
    include_router_once('sources',source_intake.router)

from app import observability
if hasattr(observability,'router'):
    include_router_once('observability',observability.router)

from app import asset_intelligence
if hasattr(asset_intelligence,'router'):
    include_router_once('asset_intelligence',asset_intelligence.router)









