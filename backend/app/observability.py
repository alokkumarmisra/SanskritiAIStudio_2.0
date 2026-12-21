"""Local, provider-neutral execution tracking for AI operations."""
from __future__ import annotations
import json, re, uuid
from datetime import datetime, timezone
from typing import Any, Literal
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, select, func
from sqlalchemy.orm import Mapped, mapped_column
from app.main import Base, Project, Provider, Session, Setting

router=APIRouter(prefix='/api/v1/observability',tags=['AI Observability'])
def utcnow(): return datetime.now(timezone.utc)
def elapsed_ms(start:datetime,end:datetime)->int:
    if start.tzinfo is None:start=start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:end=end.replace(tzinfo=timezone.utc)
    return max(0,int((end-start).total_seconds()*1000))
def redact_sensitive(text:str)->str:
    text=re.sub(r'(?i)(api[_-]?key|token|password|secret|authorization)(\s*[=:]\s*)([^\s,;]+)',r'\1\2[REDACTED]',text)
    text=re.sub(r'(?i)bearer\s+[A-Za-z0-9._~+/-]+=*','Bearer [REDACTED]',text)
    return text

class AIEventSchema(BaseModel):
    execution_id:str; correlation_id:str; parent_execution_id:str|None=None; project_id:str|None=None
    studio_id:str|None=None; workflow_id:str|None=None; stage_id:str|None=None; provider_id:str|None=None
    model_id:str|None=None; event_type:str; timestamp_utc:datetime; sequence_number:int=Field(ge=1)
    severity:Literal['DEBUG','INFO','WARNING','ERROR','CRITICAL']='INFO'; payload:dict[str,Any]={}

class AIExecution(Base):
    __tablename__='ai_executions'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    correlation_id:Mapped[str]=mapped_column(String(36),index=True); parent_execution_id:Mapped[str|None]=mapped_column(String(36),nullable=True,index=True)
    project_id:Mapped[str|None]=mapped_column(ForeignKey('projects.id',ondelete='SET NULL'),nullable=True,index=True)
    studio_id:Mapped[str|None]=mapped_column(String(40),nullable=True,index=True); workflow_id:Mapped[str|None]=mapped_column(String(120),nullable=True)
    operation_type:Mapped[str]=mapped_column(String(100)); provider_id:Mapped[str|None]=mapped_column(String(40),nullable=True,index=True)
    model_id:Mapped[str|None]=mapped_column(String(255),nullable=True); status:Mapped[str]=mapped_column(String(24),default='QUEUED',index=True)
    current_stage:Mapped[str]=mapped_column(String(120),default='Queued'); started_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True,index=True)
    completed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True); duration_ms:Mapped[int|None]=mapped_column(Integer,nullable=True)
    input_tokens:Mapped[int|None]=mapped_column(Integer,nullable=True); output_tokens:Mapped[int|None]=mapped_column(Integer,nullable=True); total_tokens:Mapped[int|None]=mapped_column(Integer,nullable=True)
    tokens_per_second:Mapped[float|None]=mapped_column(); time_to_first_token_ms:Mapped[int|None]=mapped_column(Integer,nullable=True)
    token_usage_source:Mapped[str]=mapped_column(String(30),default='NOT_REPORTED'); error_code:Mapped[str|None]=mapped_column(String(80),nullable=True)
    error_message:Mapped[str]=mapped_column(Text,default=''); metadata_json:Mapped[str]=mapped_column(Text,default='{}')
    prompt_system:Mapped[str]=mapped_column(Text,default=''); prompt_user:Mapped[str]=mapped_column(Text,default='')
    response_raw:Mapped[str]=mapped_column(Text,default=''); response_parsed:Mapped[str]=mapped_column(Text,default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,index=True); sequence_number:Mapped[int]=mapped_column(Integer,default=0)

class AIExecutionStage(Base):
    __tablename__='ai_execution_stages'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4())); execution_id:Mapped[str]=mapped_column(ForeignKey('ai_executions.id',ondelete='CASCADE'),index=True)
    stage_id:Mapped[str]=mapped_column(String(80)); parent_stage_id:Mapped[str|None]=mapped_column(String(80),nullable=True); stage_name:Mapped[str]=mapped_column(String(120))
    status:Mapped[str]=mapped_column(String(24),default='WAITING'); started_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
    completed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True); duration_ms:Mapped[int|None]=mapped_column(Integer,nullable=True)
    input_reference:Mapped[str]=mapped_column(Text,default=''); output_reference:Mapped[str]=mapped_column(Text,default=''); metadata_json:Mapped[str]=mapped_column(Text,default='{}')

class AIExecutionEvent(Base):
    __tablename__='ai_execution_events'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4())); execution_id:Mapped[str]=mapped_column(ForeignKey('ai_executions.id',ondelete='CASCADE'),index=True)
    sequence_number:Mapped[int]=mapped_column(Integer); event_type:Mapped[str]=mapped_column(String(60),index=True); severity:Mapped[str]=mapped_column(String(12),default='INFO')
    timestamp:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,index=True); payload_json:Mapped[str]=mapped_column(Text,default='{}')

class AIObservabilityService:
    """Best-effort event persistence. Tracking failures never replace operation errors."""
    @staticmethod
    def settings()->dict[str,Any]:
        defaults={'monitoring_enabled':True,'prompt_capture':False,'response_capture':False,'reasoning_metadata_capture':False,'debug_logs':False,'hardware_polling_interval':5,'stream_batch_interval_ms':250,'execution_retention_days':30,'log_retention_days':7,'prompt_redaction':True,'max_event_buffer':500,'max_subscriptions':10}
        try:
            with Session() as s:
                for k in defaults:
                    row=s.get(Setting,'observability.'+k)
                    if row:
                        try: defaults[k]=json.loads(row.value)
                        except Exception: pass
        except Exception: pass
        return defaults
    @staticmethod
    def create_execution(project_id:str|None,operation_type:str,provider_id:str|None,model_id:str|None,workflow_id:str|None=None,studio_id:str|None=None,parent_execution_id:str|None=None)->str:
        eid=str(uuid.uuid4()); row=AIExecution(id=eid,correlation_id=str(uuid.uuid4()),parent_execution_id=parent_execution_id,project_id=project_id,operation_type=operation_type,provider_id=provider_id,model_id=model_id,workflow_id=workflow_id,studio_id=studio_id,status='INITIALIZING',current_stage='Preparing Prompt')
        try:
            with Session.begin() as s:s.add(row)
            AIObservabilityService.event(eid,'job.created',{'operation_type':operation_type}); AIObservabilityService.event(eid,'job.initializing',{'stage':'Preparing Prompt'})
        except Exception: pass
        return eid
    @staticmethod
    def event(execution_id:str,event_type:str,payload:dict[str,Any]|None=None,severity:str='INFO'):
        try:
            with Session.begin() as s:
                row=s.get(AIExecution,execution_id)
                if not row:return
                row.sequence_number+=1
                schema=AIEventSchema(execution_id=execution_id,correlation_id=row.correlation_id,parent_execution_id=row.parent_execution_id,project_id=row.project_id,studio_id=row.studio_id,workflow_id=row.workflow_id,provider_id=row.provider_id,model_id=row.model_id,event_type=event_type,timestamp_utc=utcnow(),sequence_number=row.sequence_number,severity=severity,payload=payload or {})
                # Streaming response content is only retained when explicitly enabled.
                data=schema.payload
                if event_type=='response.delta' and not AIObservabilityService.settings().get('response_capture'): data={k:v for k,v in data.items() if k!='text'}
                s.add(AIExecutionEvent(execution_id=execution_id,sequence_number=row.sequence_number,event_type=event_type,severity=severity,payload_json=json.dumps(data,ensure_ascii=False)))
        except Exception: pass
    @staticmethod
    def status(execution_id:str,status:str,stage:str|None=None,error:str=''):
        try:
            with Session.begin() as s:
                r=s.get(AIExecution,execution_id)
                if not r:return
                r.status=status
                if stage:r.current_stage=stage
                if status=='RUNNING' and not r.started_at:r.started_at=utcnow()
                if status in ('COMPLETED','FAILED','CANCELLED','INTERRUPTED'):
                    r.completed_at=utcnow();r.duration_ms=elapsed_ms(r.started_at or r.created_at,r.completed_at)
                if error:r.error_message=error[:2000]
        except Exception:pass
        AIObservabilityService.event(execution_id,{'RUNNING':'job.started','COMPLETED':'job.completed','FAILED':'job.failed','CANCELLED':'job.cancelled'}.get(status,'job.progress'),{'status':status,'stage':stage,'error':error[:500] if error else ''},'ERROR' if status=='FAILED' else 'INFO')
    @staticmethod
    def stage(execution_id:str,stage_id:str,name:str,status:str,started_at:datetime|None=None,input_reference:str='',output_reference:str=''):
        try:
            with Session.begin() as s:
                row=s.scalar(select(AIExecutionStage).where(AIExecutionStage.execution_id==execution_id,AIExecutionStage.stage_id==stage_id))
                if not row:row=AIExecutionStage(execution_id=execution_id,stage_id=stage_id,stage_name=name);s.add(row)
                row.stage_name=name;row.status=status
                if status=='RUNNING':row.started_at=started_at or utcnow()
                if status in ('COMPLETED','FAILED','SKIPPED'):
                    row.completed_at=utcnow()
                    if row.started_at:row.duration_ms=elapsed_ms(row.started_at,row.completed_at)
                if input_reference:row.input_reference=input_reference[:500]
                if output_reference:row.output_reference=output_reference[:500]
        except Exception:pass

def execution_dict(x:AIExecution,project_name:str=''):
    return {'execution_id':x.id,'correlation_id':x.correlation_id,'parent_execution_id':x.parent_execution_id,'project_id':x.project_id,'project_name':project_name,'studio_id':x.studio_id,'workflow_id':x.workflow_id,'operation_type':x.operation_type,'provider_id':x.provider_id,'model_id':x.model_id,'status':x.status,'current_stage':x.current_stage,'started_at':x.started_at.isoformat() if x.started_at else None,'completed_at':x.completed_at.isoformat() if x.completed_at else None,'duration_ms':x.duration_ms,'input_tokens':x.input_tokens,'output_tokens':x.output_tokens,'total_tokens':x.total_tokens,'tokens_per_second':x.tokens_per_second,'time_to_first_token_ms':x.time_to_first_token_ms,'token_usage_source':x.token_usage_source,'error_message':x.error_message,'sequence_number':x.sequence_number,'prompt_capture':bool(x.prompt_system or x.prompt_user),'response_capture':bool(x.response_raw)}

@router.get('/executions')
def list_executions(project_id:str|None=None,status:str|None=None,limit:int=100):
    with Session() as s:
        q=select(AIExecution,Project.project_name).outerjoin(Project,Project.id==AIExecution.project_id).order_by(AIExecution.created_at.desc()).limit(min(max(limit,1),500))
        if project_id:q=q.where(AIExecution.project_id==project_id)
        if status:q=q.where(AIExecution.status==status.upper())
        return [execution_dict(x,n or '') for x,n in s.execute(q)]
@router.get('/executions/{execution_id}')
def get_execution(execution_id:str):
    with Session() as s:
        x=s.get(AIExecution,execution_id)
        if not x:raise HTTPException(404,'Execution not found')
        p=s.get(Project,x.project_id) if x.project_id else None
        settings=AIObservabilityService.settings();out=execution_dict(x,p.project_name if p else '')
        out.update(prompt_system=x.prompt_system if settings['prompt_capture'] else '',prompt_user=x.prompt_user if settings['prompt_capture'] else '',response_raw=x.response_raw if settings['response_capture'] else '',response_parsed=x.response_parsed if settings['response_capture'] else '')
        out['stages']=[{'stage_id':z.stage_id,'parent_stage_id':z.parent_stage_id,'stage_name':z.stage_name,'status':z.status,'started_at':z.started_at.isoformat() if z.started_at else None,'completed_at':z.completed_at.isoformat() if z.completed_at else None,'duration_ms':z.duration_ms,'input_reference':z.input_reference,'output_reference':z.output_reference} for z in s.scalars(select(AIExecutionStage).where(AIExecutionStage.execution_id==execution_id).order_by(AIExecutionStage.id))]
        return out
@router.get('/executions/{execution_id}/events')
def get_events(execution_id:str,after:int=0,limit:int=500):
    with Session() as s:
        if not s.get(AIExecution,execution_id):raise HTTPException(404,'Execution not found')
        rows=s.scalars(select(AIExecutionEvent).where(AIExecutionEvent.execution_id==execution_id,AIExecutionEvent.sequence_number>after).order_by(AIExecutionEvent.sequence_number).limit(min(max(limit,1),1000)))
        return [{'execution_id':r.execution_id,'sequence_number':r.sequence_number,'event_type':r.event_type,'severity':r.severity,'timestamp_utc':r.timestamp.isoformat(),'payload':json.loads(r.payload_json)} for r in rows]
@router.get('/executions/{execution_id}/stages')
def get_stages(execution_id:str):return get_execution(execution_id)['stages']
@router.get('/executions/{execution_id}/logs')
def get_logs(execution_id:str):return get_events(execution_id,limit=1000)
@router.get('/executions/{execution_id}/metrics')
def get_metrics(execution_id:str):
    x=get_execution(execution_id);return {k:x[k] for k in ('execution_id','duration_ms','input_tokens','output_tokens','total_tokens','tokens_per_second','time_to_first_token_ms','token_usage_source')}
@router.put('/settings')
def update_settings(data:dict[str,Any]):
    allowed=set(AIObservabilityService.settings())
    if set(data)-allowed:raise HTTPException(422,'Unsupported monitoring setting')
    with Session.begin() as s:
        for k,v in data.items():
            row=s.get(Setting,'observability.'+k)
            if row:row.value=json.dumps(v)
            else:s.add(Setting(key='observability.'+k,value=json.dumps(v)))
    return AIObservabilityService.settings()
@router.get('/settings')
def get_settings():return AIObservabilityService.settings()
@router.get('/analytics/summary')
def analytics_summary():
    with Session() as s:
        rows=list(s.scalars(select(AIExecution)))
    done=[x for x in rows if x.status=='COMPLETED'];failed=[x for x in rows if x.status=='FAILED'];dur=[x.duration_ms for x in done if x.duration_ms is not None];tt=[x.time_to_first_token_ms for x in done if x.time_to_first_token_ms is not None];speeds=[x.tokens_per_second for x in done if x.tokens_per_second is not None]
    return {'total':len(rows),'successful':len(done),'failed':len(failed),'cancelled':sum(x.status=='CANCELLED' for x in rows),'average_duration_ms':sum(dur)/len(dur) if dur else None,'average_time_to_first_token_ms':sum(tt)/len(tt) if tt else None,'average_tokens_per_second':sum(speeds)/len(speeds) if speeds else None,'input_tokens':sum(x.input_tokens or 0 for x in rows) if any(x.input_tokens is not None for x in rows) else None,'output_tokens':sum(x.output_tokens or 0 for x in rows) if any(x.output_tokens is not None for x in rows) else None,'failure_rate':len(failed)/len(rows) if rows else None}
@router.get('/providers')
def providers():
    from app.main import provider_health
    with Session() as s:return [{**provider_health(p),'active_requests':s.scalar(select(func.count(AIExecution.id)).where(AIExecution.provider_id==p.provider_key,AIExecution.status.in_(['RUNNING','STREAMING','CONNECTING']))) or 0} for p in s.scalars(select(Provider))]
@router.get('/providers/health')
def provider_health_route():return providers()
@router.get('/hardware/current')
def hardware_current():
    from app.main import resources
    return resources()
@router.websocket('/ws')
async def observability_ws(ws:WebSocket):
    await ws.accept();execution_id=ws.query_params.get('execution_id');after=int(ws.query_params.get('after','0'));project_id=ws.query_params.get('project_id')
    try:
        while True:
            with Session() as s:
                if execution_id:
                    rows=list(s.scalars(select(AIExecutionEvent).where(AIExecutionEvent.execution_id==execution_id,AIExecutionEvent.sequence_number>after).order_by(AIExecutionEvent.sequence_number).limit(100)))
                    if not rows:
                        x=s.get(AIExecution,execution_id)
                        await ws.send_json({'type':'heartbeat','execution_id':execution_id,'status':x.status if x else 'UNKNOWN'})
                    for r in rows:
                        await ws.send_json({'execution_id':r.execution_id,'sequence_number':r.sequence_number,'event_type':r.event_type,'severity':r.severity,'timestamp_utc':r.timestamp.isoformat(),'payload':json.loads(r.payload_json)});after=r.sequence_number
                else:
                    q=select(AIExecution,Project.project_name).outerjoin(Project,Project.id==AIExecution.project_id).order_by(AIExecution.created_at.desc()).limit(100)
                    if project_id:q=q.where(AIExecution.project_id==project_id)
                    await ws.send_json({'type':'snapshot','executions':[execution_dict(x,n or '') for x,n in s.execute(q)]})
            import asyncio;await asyncio.sleep(.75 if execution_id else 2)
    except WebSocketDisconnect:pass

