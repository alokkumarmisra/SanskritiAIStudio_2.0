from __future__ import annotations
import hashlib, io, json, mimetypes, shutil, subprocess, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column
from PIL import Image
from docx import Document
from pypdf import PdfReader
from app.main import Base, Project, Session, engine, ROOT

router = APIRouter(tags=['Creative Intelligence · Sources'])
ALLOWED = {'.txt','.md','.pdf','.docx','.wav','.mp3','.mp4','.mov','.png','.jpg','.jpeg','.webp'}
MAX_BYTES = 200 * 1024 * 1024

def utcnow(): return datetime.now(timezone.utc)

class SourceFile(Base):
    __tablename__ = 'source_files'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey('projects.id', ondelete='CASCADE'), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    source_title: Mapped[str] = mapped_column(String(255), default='')
    description: Mapped[str] = mapped_column(Text, default='')
    source_type: Mapped[str] = mapped_column(String(30))
    extension: Mapped[str] = mapped_column(String(12))
    mime_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_path: Mapped[str] = mapped_column(Text)
    extraction_status: Mapped[str] = mapped_column(String(24), default='PENDING', index=True)
    processing_status: Mapped[str] = mapped_column(String(24), default='REGISTERED')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class SourceExtraction(Base):
    __tablename__ = 'source_extractions'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id: Mapped[str] = mapped_column(ForeignKey('source_files.id', ondelete='CASCADE'), unique=True, index=True)
    extracted_text_path: Mapped[str|None] = mapped_column(Text, nullable=True)
    extracted_text: Mapped[str] = mapped_column(Text, default='')
    metadata_json: Mapped[str] = mapped_column(Text, default='{}')
    page_references: Mapped[str] = mapped_column(Text, default='[]')
    errors_json: Mapped[str] = mapped_column(Text, default='[]')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)



def serialize(row: SourceFile):
    return {'id':row.id,'source_id':row.id,'project_id':row.project_id,'file_name':row.file_name,'source_title':row.source_title,'description':row.description,'source_type':row.source_type,'extension':row.extension,'mime_type':row.mime_type,'size_bytes':row.size_bytes,'extraction_status':row.extraction_status,'processing_status':row.processing_status,'created_at':row.created_at.isoformat()}

def verify_file(ext: str, data: bytes, path: Path) -> str:
    if ext in ('.txt','.md'):
        if b'\x00' in data[:4096]: raise ValueError('Text file contains binary data')
        return 'text/markdown' if ext=='.md' else 'text/plain'
    if ext=='.pdf':
        if not data.startswith(b'%PDF-'): raise ValueError('File content is not a PDF')
        return 'application/pdf'
    if ext=='.docx':
        if not zipfile.is_zipfile(io.BytesIO(data)): raise ValueError('File content is not a DOCX document')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos=z.infolist()
            if sum(x.file_size for x in infos)>512*1024*1024 or any(x.file_size>0 and x.compress_size==0 for x in infos): raise ValueError('DOCX expands beyond the safe processing limit')
            if any(x.compress_size and x.file_size/x.compress_size>1000 for x in infos): raise ValueError('DOCX compression ratio is unsafe')
            if 'word/document.xml' not in z.namelist(): raise ValueError('DOCX document body is missing')
        return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    if ext in ('.png','.jpg','.jpeg','.webp'):
        try:
            with Image.open(io.BytesIO(data)) as im: im.verify()
        except Exception as e: raise ValueError('Image integrity check failed') from e
        return Image.MIME.get(Image.open(io.BytesIO(data)).format, 'application/octet-stream')
    if ext in ('.wav','.mp3','.mp4','.mov'):
        if not shutil.which('ffprobe'): raise ValueError('FFprobe is required to validate audio/video files')
        try:
            p=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type:format=format_name','-of','json',str(path)],capture_output=True,text=True,timeout=15)
            if p.returncode or not p.stdout.strip(): raise ValueError('Media file integrity check failed')
            info=json.loads(p.stdout);types={x.get('codec_type') for x in info.get('streams',[])};wanted='audio' if ext in ('.wav','.mp3') else 'video'
            if wanted not in types: raise ValueError(f'File extension does not match actual media content; expected {wanted}')
        except subprocess.TimeoutExpired as e: raise ValueError('Media validation timed out') from e
        return mimetypes.guess_type('source'+ext)[0] or 'application/octet-stream'
    raise ValueError('Unsupported file type')

def decode_text(data: bytes) -> tuple[str,str]:
    if data.startswith((b'\xff\xfe',b'\xfe\xff')): return data.decode('utf-16'), 'utf-16'
    if data.startswith(b'\xef\xbb\xbf'): return data.decode('utf-8-sig'), 'utf-8-sig'
    try:return data.decode('utf-8'),'utf-8'
    except UnicodeDecodeError:pass
    if len(data)>3 and data.count(b'\x00')>len(data)//4:
        try:return data.decode('utf-16'),'utf-16'
        except UnicodeDecodeError:pass
    try:return data.decode('cp1252'),'cp1252'
    except UnicodeDecodeError as e:raise ValueError('Unable to decode text as UTF-8, UTF-16 or Windows-1252') from e
def metadata_for(path: Path, ext: str, content: bytes) -> tuple[str,dict[str,Any],list[dict[str,Any]]]:
    if ext in ('.txt','.md'):
        text,encoding=decode_text(content)
        refs=[]; lines=text.splitlines()
        if ext=='.md':
            for i,line in enumerate(lines,1):
                if line.lstrip().startswith('#'): refs.append({'type':'heading','line':i,'text':line.lstrip('# ').strip()})
        return text, {'encoding':encoding,'line_count':len(lines),'format':ext[1:]}, refs
    if ext=='.pdf':
        reader=PdfReader(str(path), strict=False); pages=[]; refs=[]; errors=[]
        for i,page in enumerate(reader.pages,1):
            try:
                txt=page.extract_text() or ''; pages.append(f'[Page {i}]\n{txt}'); refs.append({'type':'page','page':i,'characters':len(txt)})
                if not txt.strip(): errors.append({'page':i,'error':'No extractable text; page may contain only images'})
            except Exception as e: errors.append({'page':i,'error':str(e)})
        return '\n\n'.join(pages), {'page_count':len(reader.pages)}, refs
    if ext=='.docx':
        doc=Document(str(path)); lines=[]; refs=[]
        for i,p in enumerate(doc.paragraphs,1):
            if p.text.strip():
                style=p.style.name if p.style else 'Normal'; lines.append(p.text); refs.append({'type':'paragraph','paragraph':i,'style':style,'text':p.text[:300]})
        for ti,table in enumerate(doc.tables,1):
            lines.append(f'[Table {ti}]')
            for row in table.rows: lines.append(' | '.join(cell.text for cell in row.cells))
        return '\n'.join(lines), {'paragraph_count':len(doc.paragraphs),'table_count':len(doc.tables)}, refs
    if ext in ('.wav','.mp3','.mp4','.mov'):
        p=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],capture_output=True,text=True,timeout=20)
        if p.returncode: raise ValueError(p.stderr[-1200:] or 'FFprobe failed')
        m=json.loads(p.stdout); return '', {'format':m.get('format',{}),'streams':m.get('streams',[])}, []
    if ext in ('.png','.jpg','.jpeg','.webp'):
        with Image.open(path) as im: return '', {'width':im.width,'height':im.height,'format':im.format,'mode':im.mode}, []
    raise ValueError('Unsupported extractor')

@router.post('/api/v1/projects/{project_id}/sources')
async def upload_sources(project_id: str, files: list[UploadFile]=File(...), source_title: str=Form(''), description: str=Form('')):
    with Session() as s: project=s.get(Project,project_id)
    if not project: raise HTTPException(404,'Project not found')
    out=[]; errors=[]
    base=Path(project.storage_path).resolve(); project_root=(Path(__import__('app.main',fromlist=['ROOT']).ROOT)/'projects'/project.id).resolve()
    if project_root not in base.parents and base!=project_root: raise HTTPException(400,'Project storage path is outside the configured project root')
    expected=(ROOT/'projects'/project.id).resolve()
    if base!=expected: raise HTTPException(400,'Project storage path is outside the configured project root')
    target=(base/'source').resolve()
    if base not in target.parents: raise HTTPException(400,'Unsafe source path')
    target.mkdir(parents=True,exist_ok=True)
    for upload in files:
        name=Path(upload.filename or 'unnamed').name
        ext=Path(name).suffix.lower()
        if ext not in ALLOWED: errors.append({'file_name':name,'error':'Unsupported file extension'}); continue
        data=await upload.read(MAX_BYTES+1)
        if not data: errors.append({'file_name':name,'error':'File is empty'}); continue
        if len(data)>MAX_BYTES: errors.append({'file_name':name,'error':'File exceeds 200 MiB limit'}); continue
        digest=hashlib.sha256(data).hexdigest()
        with Session() as s: duplicate=s.scalar(select(SourceFile).where(SourceFile.project_id==project_id,SourceFile.sha256==digest))
        if duplicate: errors.append({'file_name':name,'error':'Duplicate file already registered','duplicate_source_id':duplicate.id}); continue
        sid=str(uuid.uuid4()); safe_name=f'{sid}{ext}'; dest=(target/safe_name).resolve()
        if target not in dest.parents: errors.append({'file_name':name,'error':'Unsafe file path'}); continue
        try:
            dest.write_bytes(data)
            mime=verify_file(ext,data,dest)
            row=SourceFile(id=sid,project_id=project_id,file_name=name,source_title=source_title.strip() or Path(name).stem,description=description,source_type=ext[1:].upper(),extension=ext,mime_type=mime,size_bytes=len(data),sha256=digest,storage_path=str(dest))
            with Session.begin() as s:s.add(row)
            out.append(serialize(row))
        except Exception as e:
            dest.unlink(missing_ok=True); errors.append({'file_name':name,'error':str(e)})
        finally: await upload.close()
    return {'sources':out,'errors':errors}

class TextSource(BaseModel): title:str=Field(min_length=1,max_length=255); content:str=Field(min_length=1,max_length=10000000); description:str=''
@router.post('/api/v1/projects/{project_id}/sources/text')
def add_text_source(project_id:str,data:TextSource):
    with Session() as s: project=s.get(Project,project_id)
    if not project: raise HTTPException(404,'Project not found')
    root=Path(project.storage_path).resolve(); expected=(ROOT/'projects'/project.id).resolve()
    if root!=expected:raise HTTPException(400,'Project storage path is outside the configured project root')
    dest=(root/'source'/f'{uuid.uuid4()}.txt').resolve()
    if root not in dest.parents: raise HTTPException(400,'Unsafe source path')
    dest.parent.mkdir(parents=True,exist_ok=True); raw=data.content.encode('utf-8'); digest=hashlib.sha256(raw).hexdigest()
    with Session() as s: dup=s.scalar(select(SourceFile).where(SourceFile.project_id==project_id,SourceFile.sha256==digest))
    if dup: raise HTTPException(409,'Duplicate source content already registered')
    dest.write_bytes(raw); row=SourceFile(project_id=project_id,file_name=data.title+'.txt',source_title=data.title,description=data.description,source_type='TEXT',extension='.txt',mime_type='text/plain',size_bytes=len(raw),sha256=digest,storage_path=str(dest))
    with Session.begin() as s:s.add(row)
    return serialize(row)

@router.get('/api/v1/projects/{project_id}/sources')
def list_sources(project_id:str):
    with Session() as s:
        if not s.get(Project,project_id): raise HTTPException(404,'Project not found')
        return [serialize(x) for x in s.scalars(select(SourceFile).where(SourceFile.project_id==project_id).order_by(SourceFile.created_at.desc()))]
@router.get('/api/v1/sources/{source_id}')
def get_source(source_id:str):
    with Session() as s:
        row=s.get(SourceFile,source_id)
        if not row: raise HTTPException(404,'Source not found')
        extraction=s.scalar(select(SourceExtraction).where(SourceExtraction.source_id==source_id))
        return {'source':serialize(row),'extraction':({'text':extraction.extracted_text,'metadata':json.loads(extraction.metadata_json),'references':json.loads(extraction.page_references),'errors':json.loads(extraction.errors_json)} if extraction else None)}
@router.delete('/api/v1/sources/{source_id}')
def delete_source(source_id:str):
    with Session.begin() as s:
        row=s.get(SourceFile,source_id)
        if not row: raise HTTPException(404,'Source not found')
        if row.extraction_status not in ('PENDING','FAILED'): raise HTTPException(409,'Only unprocessed or failed sources can be removed')
        path=Path(row.storage_path); path.unlink(missing_ok=True); s.delete(row)
    return {'deleted':True}
@router.post('/api/v1/sources/{source_id}/extract')
def extract_source(source_id:str):
    with Session.begin() as s:
        row=s.get(SourceFile,source_id)
        if not row: raise HTTPException(404,'Source not found')
        if not Path(row.storage_path).is_file(): row.extraction_status='FAILED'; raise HTTPException(422,'Original source file is missing or inaccessible')
        row.extraction_status='PROCESSING'; src=SourceFile(id=row.id,project_id=row.project_id,file_name=row.file_name,source_title=row.source_title,description=row.description,source_type=row.source_type,extension=row.extension,mime_type=row.mime_type,size_bytes=row.size_bytes,sha256=row.sha256,storage_path=row.storage_path)
    try:
        content=Path(src.storage_path).read_bytes(); text,meta,refs=metadata_for(Path(src.storage_path),src.extension,content)
        errors=[]
        if src.extension=='.pdf':
            reader=PdfReader(src.storage_path,strict=False)
            for i,page in enumerate(reader.pages,1):
                try:
                    if not (page.extract_text() or '').strip(): errors.append({'page':i,'error':'No extractable text'})
                except Exception as e: errors.append({'page':i,'error':str(e)})
        if text:
            extracted=(Path(src.storage_path).parent/'extracted'/f'{source_id}.txt').resolve(); extracted.parent.mkdir(parents=True,exist_ok=True); extracted.write_text(text,encoding='utf-8')
            extracted_path=str(extracted)
        else: extracted_path=None
        with Session.begin() as s:
            row=s.get(SourceFile,source_id); row.extraction_status='COMPLETED'
            item=s.scalar(select(SourceExtraction).where(SourceExtraction.source_id==source_id))
            if item is None:item=SourceExtraction(source_id=source_id);s.add(item)
            item.extracted_text=text;item.extracted_text_path=extracted_path;item.metadata_json=json.dumps(meta,ensure_ascii=False);item.page_references=json.dumps(refs,ensure_ascii=False);item.errors_json=json.dumps(errors,ensure_ascii=False)
        return {'source_id':source_id,'status':'COMPLETED','text':text,'metadata':meta,'references':refs,'errors':errors}
    except Exception as e:
        with Session.begin() as s:
            row=s.get(SourceFile,source_id); row.extraction_status='FAILED'
            item=s.scalar(select(SourceExtraction).where(SourceExtraction.source_id==source_id))
            if item is None:s.add(SourceExtraction(source_id=source_id,errors_json=json.dumps([str(e)])))
            else:item.errors_json=json.dumps([str(e)])
        raise HTTPException(422,f'Extraction failed: {e}')
@router.get('/api/v1/sources/{source_id}/extraction')
def get_extraction(source_id:str):
    with Session() as s:
        row=s.get(SourceFile,source_id)
        if not row:raise HTTPException(404,'Source not found')
        item=s.scalar(select(SourceExtraction).where(SourceExtraction.source_id==source_id))
        if not item:return {'source_id':source_id,'status':row.extraction_status,'extraction':None}
        return {'source_id':source_id,'status':row.extraction_status,'text':item.extracted_text,'metadata':json.loads(item.metadata_json),'references':json.loads(item.page_references),'errors':json.loads(item.errors_json)}


from app.main import include_router_once
include_router_once('sources',router)
import sys
if 'app.creative_intelligence' not in sys.modules: import app.creative_intelligence





