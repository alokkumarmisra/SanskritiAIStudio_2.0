import { useMemo, useState, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { NavLink, useParams, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Check, Edit2, GitBranch, Play, Sparkles } from 'lucide-react';
const api=async(path:string,options?:RequestInit)=>{const r=await fetch('/api/v1'+path,{...options,headers:{'Content-Type':'application/json',...(options?.headers||{})}});const text=await r.text();if(!r.ok){let detail='';try{const d=JSON.parse(text).detail;detail=typeof d==='string'?d:Array.isArray(d)?d.map((x:any)=>x.msg||String(x)).join('; '):''}catch{}throw Error(detail||text.slice(0,200)||`Request failed (${r.status} ${r.statusText})`)}return text?JSON.parse(text):null};
type Source={id:string;file_name:string;source_title:string;extraction_status:string};type Analysis={id:string;status:string;model_id:string;summary?:any;error_message?:string};
function LinearGradient(colors: string[], direction='to bottom right'){
  const colorStops=colors.map((c,i)=>`${c} ${i/(colors.length-1)*100}%`).join(',');
  return `linear-gradient(${direction},${colorStops})`;
}
const CATEGORY_STYLE:any={
  CHARACTER:{icon:'👤',color:LinearGradient(['#3b82f6','1d4ed8']),label:'Character'},
  LOCATION:{icon:'📍',color:LinearGradient(['#10b981','059669']),label:'Location'},
  OBJECT:{icon:'📦',color:LinearGradient(['#8b5cf6','7c3aed']),label:'Object'},
  EVENT:{icon:'⚡',color:LinearGradient(['#f97316','ef4444']),label:'Event'},
  RELATIONSHIP:{icon:'🔗',color:LinearGradient(['#ec4899','db2777']),label:'Relationship'}
};
function badgeColor(status:string){
  switch(status){
    case 'APPROVED':return {bg:'rgba(34,197,94,0.2)',border:'rgba(34,197,94,0.5)',text:'#22c55e'};
    case 'REJECTED':return {bg:'rgba(239,68,68,0.2)',border:'rgba(239,68,68,0.5)',text:'#ef4444'};
    case 'NEEDS_REVIEW':return {bg:'rgba(245,158,11,0.2)',border:'rgba(245,158,11,0.5)',text:'#f59e0b'};
    case 'PENDING_REVIEW':return {bg:'rgba(236,72,61,0.2)',border:'rgba(236,72,61,0.5)',text:'#ec483d'};
    default:return {bg:'rgba(118,118,131,0.2)',border:'rgba(118,118,131,0.5)',text:'#737373'};
  }
}
function statusLabel(status:string){
  switch(status){
    case 'NEEDS_REVIEW':return 'Needs Review';
    case 'PENDING_REVIEW':return 'Pending';
    case 'APPROVED':return 'Approved';
    case 'REJECTED':return 'Rejected';
    case 'USER_CREATED':return 'User Created';
    default:return status;
  }
}
function Dialog({open,onClose,title,body,actions}:{open:boolean;onClose:()=>void;title?:string;body?:React.ReactNode;actions?:React.ReactNode}){
  useEffect(()=>{
    if(!open)return;
    const onKey=(e:KeyboardEvent)=>{if(e.key==='Escape')onClose();};
    window.addEventListener('keydown',onKey);
    const prevOverflow=document.body.style.overflow;
    document.body.style.overflow='hidden';
    return ()=>{window.removeEventListener('keydown',onKey);document.body.style.overflow=prevOverflow;};
  },[open,onClose]);
  if(!open)return null;
  return createPortal(
    <div className="dialog-backdrop" onClick={onClose}>
      <div className="dialog-panel" role="dialog" aria-modal="true" aria-label={title} onClick={e=>e.stopPropagation()}>
        {title&&<div className="dialog-head"><div className="dialog-title">{title}</div><button className="dialog-close" aria-label="Close" onClick={onClose}>✕</button></div>}
        {body&&<div className="dialog-body">{body}</div>}
        {actions&&<div className="dialog-actions">{actions}</div>}
      </div>
    </div>,
    document.body
  );
}
interface ExtractDetailProps{
  item:any;
  category:'CHARACTER'|'LOCATION'|'OBJECT'|'EVENT'|'RELATIONSHIP';
  project:string;
  qc:any;
}
function ExtractDetail({item,category,project,qc}:ExtractDetailProps){
  const [editMode,setEditMode]=useState(false);
  const [draft,setDraft]=useState<any>({});
  const [note,setNote]=useState('');
  useEffect(()=>{setDraft({...item});},[item]);
  const fieldGroups=()=>{
    switch(category){
      case 'CHARACTER':return [
        {key:'name',label:'Name',type:'text'},
        {key:'character_type',label:'Type',type:'text'},
        {key:'narrative_role',label:'Narrative Role',type:'text'},
        {key:'description',label:'Description',type:'textarea'},
      ];
      case 'LOCATION':return [
        {key:'name',label:'Name',type:'text'},
        {key:'category',label:'Category',type:'text'},
        {key:'description',label:'Description',type:'textarea'},
      ];
      case 'OBJECT':return [
        {key:'name',label:'Name',type:'text'},
        {key:'category',label:'Category',type:'text'},
        {key:'description',label:'Description',type:'textarea'},
        {key:'importance',label:'Importance',type:'text'},
      ];
      case 'EVENT':return [
        {key:'title',label:'Title',type:'text'},
        {key:'importance',label:'Importance',type:'text'},
        {key:'narrative_position',label:'Narrative Position',type:'text'},
        {key:'description',label:'Description',type:'textarea'},
        {key:'source_text',label:'Source Text',type:'textarea'},
      ];
      case 'RELATIONSHIP':return [
        {key:'relationship_type',label:'Relationship Type',type:'text'},
        {key:'description',label:'Description',type:'textarea'},
        {key:'evidence',label:'Evidence',type:'textarea'},
      ];
    }
    return [];
  };
  const endpoint=category==='CHARACTER'?`/characters/${item.id}`:category==='LOCATION'?`/locations/${item.id}`:category==='OBJECT'?`/objects/${item.id}`:category==='EVENT'?`/events/${item.id}`:`/relationships/${item.id}`;
  const saveEdit=async()=>{
    try{
      const clean:any={};
      for(const f of fieldGroups()){
        if(draft[f.key]!==undefined) clean[f.key]=draft[f.key];
      }
      await api(endpoint,{method:'PUT',body:JSON.stringify(clean)});
      setEditMode(false);
      setNote('Saved. Original AI output preserved in record history.');
      qc.invalidateQueries({queryKey:['entities',project,category.toLowerCase()]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){setNote(String(e));}
  };
  const rejectRecord=async()=>{
    if(!window.confirm('Reject this '+category.toLowerCase()+' record?'))return;
    try{
      const reason=window.prompt('Rejection reason (optional):','');
      await api(`/extraction-records/${item.id}/reject`,{method:'POST',body:JSON.stringify({rejection_reason:reason})});
      qc.invalidateQueries({queryKey:['entities',project,category.toLowerCase()]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){window.alert(String(e));}
  };
  const approveRecord=async()=>{
    try{
      await api(`/extraction-records/${item.id}/approve`,{method:'POST'});
      qc.invalidateQueries({queryKey:['entities',project,category.toLowerCase()]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){window.alert(String(e));}
  };
  const detailRows=()=>{
    switch(category){
      case 'CHARACTER':return [
        ['ID',item.id],
        ['Name',item.name],
        ['Type',item.character_type||'-'],
        ['Role',item.narrative_role||'-'],
        ['Confidence',item.confidence?.toFixed(2)||'-'],
        ['Classification',item.classification||'EXPLICIT'],
        ['Aliases',item.aliases?.length?item.aliases.join(', '):'None specified'],
        ['Attributes',item.attributes_json?'See expanded data':'Not specified in source'],
        ['Actions',item.actions_json?'See expanded data':'Not specified in source'],
        ['Emotions',item.emotions_json?'See expanded data':'Not specified in source'],
        ['Source Evidence',item.source_refs_json?JSON.parse(item.source_refs_json)[0]?.evidence||'-':'-'],
        ['User Overrides',item.user_overrides?Object.keys(JSON.parse(item.user_overrides||'{}')).length>0?'Present':'None':'None'],
        ['Version',item.version||1],
        ['Created',item.created_at?.slice(0,16)||'-'],
        ['Updated',item.updated_at?.slice(0,16)||'-'],
      ];
      case 'LOCATION':return [
        ['ID',item.id],
        ['Name',item.name],
        ['Category',item.category||'-'],
        ['Description',item.description||'Not specified in source'],
        ['Confidence',item.confidence?.toFixed(2)||'-'],
        ['Classification',item.classification||'EXPLICIT'],
        ['Attributes',item.attributes_json?'See expanded data':'Not specified in source'],
        ['Source Evidence',item.source_refs_json?JSON.parse(item.source_refs_json)[0]?.evidence||'-':'-'],
        ['User Overrides',item.user_overrides?Object.keys(JSON.parse(item.user_overrides||'{}')).length>0?'Present':'None':'None'],
        ['Version',item.version||1],
        ['Created',item.created_at?.slice(0,16)||'-'],
        ['Updated',item.updated_at?.slice(0,16)||'-'],
      ];
      case 'OBJECT':return [
        ['ID',item.id],
        ['Name',item.name],
        ['Category',item.category||'other'],
        ['Description',item.description||'Not specified in source'],
        ['Importance',item.importance||'-'],
        ['Confidence',item.confidence?.toFixed(2)||'-'],
        ['Classification',item.classification||'EXPLICIT'],
        ['Attributes',item.attributes_json?'See expanded data':'Not specified in source'],
        ['Source Evidence',item.source_refs_json?JSON.parse(item.source_refs_json)[0]?.evidence||'-':'-'],
        ['User Overrides',item.user_overrides?Object.keys(JSON.parse(item.user_overrides||'{}')).length>0?'Present':'None':'None'],
        ['Version',item.version||1],
        ['Created',item.created_at?.slice(0,16)||'-'],
        ['Updated',item.updated_at?.slice(0,16)||'-'],
      ];
      case 'EVENT':return [
        ['ID',item.id],
        ['Title',item.title],
        ['Event Type',item.event_type||'ACTION'],
        ['Sequence',item.sequence_number||'-'],
        ['Narrative Position',item.narrative_position||'-'],
        ['Chronological Position',item.chronological_position||'undetermined'],
        ['Importance',item.importance||'-'],
        ['Description',item.description||'Not specified in source'],
        ['Source Text',item.source_text||'Not specified in source'],
        ['Confidence',item.confidence?.toFixed(2)||'-'],
        ['Classification',item.classification||'EXPLICIT'],
        ['Characters',item.characters_json?'See expanded data':'Not specified in source'],
        ['Location',item.location_id||'Not specified in source'],
        ['Objects',item.objects_json?'See expanded data':'Not specified in source'],
        ['User Overrides',item.user_overrides?Object.keys(JSON.parse(item.user_overrides||'{}')).length>0?'Present':'None':'None'],
        ['Version',item.version||1],
        ['Created',item.created_at?.slice(0,16)||'-'],
        ['Updated',item.updated_at?.slice(0,16)||'-'],
      ];
      case 'RELATIONSHIP':return [
        ['ID',item.id],
        ['Source Type',item.source_entity_type||'-'],
        ['Source ID',item.source_entity_id||'-'],
        ['Source Name',item.source_name||'-'],
        ['Relationship Type',item.relationship_type||'-'],
        ['Target Type',item.target_entity_type||'-'],
        ['Target ID',item.target_entity_id||'-'],
        ['Target Name',item.target_name||'-'],
        ['Description',item.description||'Not specified in source'],
        ['Evidence',item.evidence||'Not specified in source'],
        ['Confidence',item.confidence?.toFixed(2)||'-'],
        ['Classification',item.classification||'EXPLICIT'],
        ['Source References',item.source_refs_json?'See expanded data':'Not specified in source'],
        ['User Overrides',item.user_overrides?Object.keys(JSON.parse(item.user_overrides||'{}')).length>0?'Present':'None':'None'],
        ['Created',item.created_at?.slice(0,16)||'-'],
        ['Updated',item.updated_at?.slice(0,16)||'-'],
      ];
    }
    return [];
  };
  const title=category==='EVENT'?item.title:item.name;
  const st=statusLabel(item.approval_status||'NEEDS_REVIEW');
  const bc=badgeColor(item.approval_status||'NEEDS_REVIEW');
  return (
    <section className="panel" style={{marginTop:16}}>
      <div className="panel-head" style={{borderBottom:'1px solid #292a2e',paddingBottom:12,marginBottom:14}}>
        <div style={{display:'flex',alignItems:'center',gap:10}}>
          <div style={{width:32,height:32,borderRadius:6,display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'16px',background:CATEGORY_STYLE[category].color}}>{CATEGORY_STYLE[category].icon}</div>
          <div>
            <div style={{fontWeight:600,fontSize:14}}>{title||'Unnamed'}</div>
            <div style={{fontSize:11,color:'#64748b'}}>{category + ' - ' + st}</div>
          </div>
          <div style={{marginLeft:'auto',display:'flex',gap:8,alignItems:'center'}}>
            {editMode ? (
              <>
                <button className="secondary" style={{padding:'6px 10px',fontSize:'11px'}} onClick={()=>{setDraft({...item});setEditMode(false);setNote('Cancelled.')}}>Cancel</button>
                <button className="primary" style={{padding:'6px 12px',fontSize:'11px'}} onClick={saveEdit}>Save</button>
              </>
            ) : (
              <>
                {item.approval_status!=='APPROVED' && <button className="secondary" style={{padding:'6px 10px',fontSize:'11px'}} onClick={approveRecord}>Approve</button>}
                {item.approval_status!=='APPROVED' && item.approval_status!=='REJECTED' && <button className="secondary" style={{padding:'6px 10px',fontSize:'11px',background:'#1a1b1e'}} onClick={rejectRecord}>Reject</button>}
                <button className="secondary" style={{padding:'6px 10px',fontSize:'11px'}} onClick={()=>setEditMode(true)}><Edit2 size={13}/> Edit</button>
              </>
            )}
          </div>
        </div>
      </div>
      {editMode ? (
        <div style={{padding:'0 16px 16px 16px'}}>
          <div style={{fontSize:10,color:'#64748b',marginBottom:10}}>Edit fields below. Original AI output is preserved in record history.</div>
          {fieldGroups().map(f=>{
            const val=draft[f.key]??'';
            return <div key={f.key} style={{marginBottom:12}}>
              <label style={{display:'block',fontSize:10,color:'#a6a8ae',marginBottom:5}}>{f.label}</label>
              {f.type==='textarea' ? (
                <textarea value={val} onChange={e=>setDraft({...draft,[f.key]:e.target.value})} rows={3} style={{width:'100%',background:'#121315',border:'1px solid #35363a',borderRadius:4,color:'#ddd',padding:10,fontSize:11,fontFamily:'inherit'}} />
              ) : (
                <input value={val} onChange={e=>setDraft({...draft,[f.key]:e.target.value})} style={{width:'100%',background:'#121315',border:'1px solid #35363a',borderRadius:4,color:'#ddd',padding:10,fontSize:11,fontFamily:'inherit'}} />
              )}
            </div>
          })}
          {note&&<div style={{marginTop:12,padding:8,background:'#211f1a',border:'1px solid #3a372d',borderRadius:5,color:'#d4c28e',fontSize:10}}>{note}</div>}
        </div>
      ) : (
        <div style={{padding:'0 16px 16px 16px',display:'grid',gridTemplateColumns:'1fr 1fr',gap:14}}>
          {detailRows().map((row,i)=>{const [k,v]=row;return <div key={i} style={{marginBottom:10}}>
            <div style={{fontSize:10,color:'#7f8188',letterSpacing:'.5px',textTransform:'uppercase',marginBottom:4}}>{k}</div>
            <div style={{fontSize:11,color:'#ddd',wordBreak:'break-word'}}>{v}</div>
          </div>})}
        </div>
      )}
    </section>
  );
}
function thumbLabel(category:string){
  switch(category){
    case 'CHARACTER':return 'Character';
    case 'LOCATION':return 'Location';
    case 'OBJECT':return 'Object';
    case 'EVENT':return 'Event';
    case 'RELATIONSHIP':return 'Relationship';
  }
  return category;
}
function thumbFields(category:string){
  switch(category){
    case 'CHARACTER':return [
      {key:'name',label:'Name',type:'text'},
      {key:'character_type',label:'Type',type:'text'},
      {key:'narrative_role',label:'Role',type:'text'},
      {key:'description',label:'Description',type:'textarea'}
    ];
    case 'LOCATION':return [
      {key:'name',label:'Name',type:'text'},
      {key:'category',label:'Category',type:'text'},
      {key:'description',label:'Description',type:'textarea'}
    ];
    case 'OBJECT':return [
      {key:'name',label:'Name',type:'text'},
      {key:'category',label:'Category',type:'text'},
      {key:'importance',label:'Importance',type:'text'},
      {key:'description',label:'Description',type:'textarea'}
    ];
    case 'EVENT':return [
      {key:'title',label:'Title',type:'text'},
      {key:'importance',label:'Importance',type:'text'},
      {key:'narrative_position',label:'Position',type:'text'},
      {key:'description',label:'Description',type:'textarea'}
    ];
    case 'RELATIONSHIP':return [
      {key:'relationship_type',label:'Relationship',type:'text'},
      {key:'description',label:'Description',type:'textarea'},
      {key:'evidence',label:'Evidence',type:'textarea'}
    ];
  }
  return [];
}
function keyInfo(category:string,item:any){
  switch(category){
    case 'CHARACTER':return [
      ['Type',item.character_type||'—'],
      ['Role',item.narrative_role||'—'],
      ['Confidence',item.confidence?.toFixed(2)||'—']
    ];
    case 'LOCATION':return [
      ['Category',item.category||'—'],
      ['Confidence',item.confidence?.toFixed(2)||'—']
    ];
    case 'OBJECT':return [
      ['Category',item.category||'—'],
      ['Importance',item.importance||'—'],
      ['Confidence',item.confidence?.toFixed(2)||'—']
    ];
    case 'EVENT':return [
      ['Importance',item.importance||'—'],
      ['Position',item.narrative_position||'—'],
      ['Confidence',item.confidence?.toFixed(2)||'—']
    ];
    case 'RELATIONSHIP':return [
      ['Type',item.relationship_type||'—'],
      ['Confidence',item.confidence?.toFixed(2)||'—']
    ];
  }
  return [];
}
interface CardProps{
  item:any;
  category:'CHARACTER'|'LOCATION'|'OBJECT'|'EVENT'|'RELATIONSHIP';
  project:string;
  qc:any;
}
function Card({item,category,project,qc}:CardProps){
  const [editing,setEditing]=useState(false);
  const [draft,setDraft]=useState<Record<string,string>>({});
  const [note,setNote]=useState('');
  const [alertMsg,setAlertMsg]=useState<string|null>(null);
  const [rejectConfirm,setRejectConfirm]=useState(false);
  const title=category==='EVENT'?item.title:item.name;
  const st=statusLabel(item.approval_status||'NEEDS_REVIEW');
  const bc=badgeColor(item.approval_status||'NEEDS_REVIEW');
  const fields=thumbFields(category);
  const info=keyInfo(category,item);
  const kindMap:any={CHARACTER:'characters',LOCATION:'locations',OBJECT:'objects',EVENT:'events',RELATIONSHIP:'relationships'};
  const kind=kindMap[category]||category.toLowerCase();
  const endpoint=category==='CHARACTER'?`/characters/${item.id}`:category==='LOCATION'?`/locations/${item.id}`:category==='OBJECT'?`/objects/${item.id}`:category==='EVENT'?`/events/${item.id}`:`/relationships/${item.id}`;
  const startEdit=()=>{
    const d:Record<string,string>={};
    for(const f of fields) d[f.key]=String(item[f.key]??'');
    setDraft(d);
    setEditing(true);
    setNote('');
  };
  const saveEdit=async()=>{
    try{
      const clean:any={};
      for(const f of fields){
        if(draft[f.key]!==undefined) clean[f.key]=draft[f.key];
      }
      await api(endpoint,{method:'PUT',body:JSON.stringify(clean)});
      setEditing(false);
      setNote('Saved.');
      qc.invalidateQueries({queryKey:['entities',project,kind]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){setNote(String(e));}
  };
  const approveRecord=async()=>{
    try{
      await api(`/extraction-records/${item.id}/approve`,{method:'POST'});
      setNote('Approved.');
      qc.invalidateQueries({queryKey:['entities',project,kind]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){setAlertMsg(String(e));}
  };
  const doReject=async()=>{
    setRejectConfirm(false);
    const reason=window.prompt('Rejection reason (optional):','');
    try{
      await api(`/extraction-records/${item.id}/reject`,{method:'POST',body:JSON.stringify({rejection_reason:reason})});
      setNote('Rejected.');
      qc.invalidateQueries({queryKey:['entities',project,kind]});
      qc.invalidateQueries({queryKey:['extraction-review',project]});
      qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
    }catch(e){setAlertMsg(String(e));}
  };
  const rejectRecord=async()=>{
    setRejectConfirm(true);
  };
  const canApprove=item.approval_status!=='APPROVED';
  const canReject=item.approval_status!=='APPROVED'&&item.approval_status!=='REJECTED';
  return (
    <>
    <article className="entity-thumb">
      <div className="thumb-head">
        <div>
          <div className="thumb-title">{title||'Unnamed'}</div>
          <div className="thumb-meta">{thumbLabel(category)} · {st}</div>
        </div>
        <button className="thumb-edit" onClick={editing?()=>setEditing(false):startEdit}><Edit2 size={13}/>{editing?'Cancel':'Edit'}</button>
      </div>
      <div className="thumb-body">
        {note&&<div className="thumb-note">{note}</div>}
        {editing ? (
          <>
            {fields.map(f=><div key={f.key}>
              <label className="thumb-lab">{f.label}</label>
              {f.type==='textarea' ? (
                <textarea value={draft[f.key]??''} onChange={e=>setDraft({...draft,[f.key]:e.target.value})} rows={2} />
              ) : (
                <input value={draft[f.key]??''} onChange={e=>setDraft({...draft,[f.key]:e.target.value})} />
              )}
            </div>)}
            <div className="thumb-actions">
              <button className="thumb-btn" onClick={()=>setEditing(false)}>Cancel</button>
              <button className="thumb-btn primary" onClick={saveEdit}>Save</button>
            </div>
          </>
        ) : (
          <>
            {info.map(([k,v],i)=><div key={i} className="thumb-row"><div className="thumb-k">{k}</div><div className="thumb-v">{v}</div></div>)}
            {item.description&&<div className="thumb-row"><div className="thumb-k">Description</div><div className="thumb-v thumb-desc">{item.description}</div></div>}
            {item.source_refs_json&&<div className="thumb-row"><div className="thumb-k">Evidence</div><div className="thumb-v thumb-desc">{String(item.source_refs_json).slice(0,160)}</div></div>}
          </>
        )}
      </div>
      <div className="thumb-foot">
        <span className="thumb-badge" style={{background:bc.bg,border:'1px solid '+bc.border,color:bc.text}}>{st}</span>
        <span className="thumb-conf">{item.confidence?.toFixed(2)||'—'}</span>
        <div className="thumb-actions">
          {canApprove&&<button className="thumb-btn secondary" onClick={approveRecord}>Approve</button>}
          {canReject&&<button className="thumb-btn secondary" onClick={rejectRecord}>Reject</button>}
          <button className="thumb-btn secondary" onClick={startEdit}>Edit</button>
        </div>
      </div>
    </article>
    <Dialog open={alertMsg!==null} onClose={()=>setAlertMsg(null)} title="Error" body={<span className="err">{alertMsg}</span>} actions={<button className="dialog-btn primary" onClick={()=>setAlertMsg(null)}>OK</button>} />
    <Dialog open={rejectConfirm} onClose={()=>setRejectConfirm(false)} title={`Reject ${thumbLabel(category)}`} body={`Are you sure you want to reject this ${thumbLabel(category).toLowerCase()} record? Rejected records cannot be re-approved.`} actions={[<button key="c" className="dialog-btn" onClick={()=>setRejectConfirm(false)}>Cancel</button>,<button key="r" className="dialog-btn primary" onClick={doReject}>Reject</button>]} />
    </>
  );
}
function CategoryCards({project,kind,title,professional}:{project:string;kind:'characters'|'locations'|'objects'|'events'|'relationships';title:string;professional:boolean}){
  const qc=useQueryClient();
  const categoryMap:any={
    characters:'CHARACTER',locations:'LOCATION',objects:'OBJECT',events:'EVENT',relationships:'RELATIONSHIP'
  };
  const cat=categoryMap[kind];
  const q=useQuery({queryKey:['entities',project,kind],queryFn:()=>api(`/projects/${project}/${kind}`)});
  const [note,setNote]=useState('');
  const [aaConfirm,setAaConfirm]=useState(false);
  const [aaResults,setAaResults]=useState<any|null>(null);
  const [aaError,setAaError]=useState<string|null>(null);
  const pendingCount=q.data?Array.isArray(q.data)?q.data.filter((x:any)=>['PENDING_REVIEW','NEEDS_REVIEW'].includes(x.approval_status)).length:(q.data.items||[]).filter((x:any)=>['PENDING_REVIEW','NEEDS_REVIEW'].includes(x.approval_status)).length:0;
  const items=q.data?Array.isArray(q.data)?q.data:(q.data.items||[]):[];
  const runApproveAll=async()=>{
    setAaConfirm(false);
    setAaError(null);
    try{
      const results:any={approved:[],already:[],blocked:[],failed:[]};
      for(const it of items){
        if(!['PENDING_REVIEW','NEEDS_REVIEW'].includes(it.approval_status||'')){
          results.already.push({id:it.id,name:it.name||it.title||it.relationship_type||'Item',reason:'Not pending'});
          continue;
        }
        try{
          await api(`/extraction-records/${it.id}/approve`,{method:'POST'});
          results.approved.push({id:it.id,name:it.name||it.title||it.relationship_type||'Item'});
        }catch(e:any){
          results.failed.push({id:it.id,name:it.name||it.title||it.relationship_type||'Item',error:e.message||String(e)});
        }
      }
      await qc.invalidateQueries({queryKey:['entities',project,kind]});
      await qc.invalidateQueries({queryKey:['extraction-review',project]});
      await qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
      setAaResults(results);
      setNote('Category approval complete.');
    }catch(e:any){setAaError(String(e));}
  };
  const openApproveAll=()=>{
    if(pendingCount===0){
      setAaError('No pending records to approve in this category.');
      return;
    }
    setAaConfirm(true);
  };
  if(q.isLoading)return <section className="panel"><div className="empty">{'Loading ' + title.toLowerCase() + '...'}</div></section>;
  if(q.isError)return <section className="panel"><div className="notice error-text">{'Could not load ' + title.toLowerCase() + '.'}</div></section>;
  return (
    <>
    <section className="panel">
      <div className="panel-head" style={{display:'flex',alignItems:'center',justifyContent:'space-between',gap:12}}>
        <div>
          <h2>{title}</h2>
          <p className="muted">Source evidence and review state are stored with each record.</p>
        </div>
        <div style={{display:'flex',alignItems:'center',gap:8}}>
          <span className="badge">{items.length} records</span>
          {pendingCount>0 && <span className="badge" style={{background:'#2b2a1c',borderColor:'#4a4230',color:'#c7b277'}}>{pendingCount} pending</span>}
          <button className="primary" style={{padding:'6px 12px',fontSize:'0.75rem'}} onClick={openApproveAll}>Approve All</button>
        </div>
      </div>
      {note&&<div style={{marginTop:-8,marginBottom:12,padding:8,background:'#211f1a',border:'1px solid #3a372d',borderRadius:5,color:'#d4c28e',fontSize:10}}>{note}</div>}
      {items.length===0 ? (
        <div className="empty">{'No ' + title.toLowerCase() + ' yet. Run analysis on an extracted text source.'}</div>
      ) : (
        <div className="entity-thumb-grid">
          {items.map((item:any)=>(
            <Card key={item.id} item={item} category={cat as any} project={project} qc={qc} />
          ))}
        </div>
      )}
    </section>
    <Dialog open={aaError!==null} onClose={()=>setAaError(null)} title="Error" body={<span className="err">{aaError}</span>} actions={<button className="dialog-btn primary" onClick={()=>setAaError(null)}>OK</button>} />
    <Dialog open={aaConfirm} onClose={()=>setAaConfirm(false)} title={`Approve All ${kind}`} body={`Approve all ${pendingCount} pending ${kind} records?`} actions={[<button key="c" className="dialog-btn" onClick={()=>setAaConfirm(false)}>Cancel</button>,<button key="r" className="dialog-btn primary" onClick={runApproveAll}>Approve All</button>]} />
    {aaResults&&<Dialog open={true} onClose={()=>setAaResults(null)} title="Approve All Results" body={[<div key="a" className="dialog-row"><b>Approved</b><span className="ok">{aaResults.approved.length}</span></div>,<div key="b" className="dialog-row"><b>Already approved</b><span>{aaResults.already.length}</span></div>,<div key="c" className="dialog-row"><b>Blocked</b><span className="warn">{aaResults.blocked.length}</span></div>,<div key="d" className="dialog-row"><b>Failed</b><span className="err">{aaResults.failed.length}</span></div>,aaResults.failed.length>0&&<div key="e" className="dialog-hint">Failed: {aaResults.failed.map((f:any)=>f.name).join(', ')}</div>]} actions={<button className="dialog-btn primary" onClick={()=>setAaResults(null)}>Close</button>} />}
    </>
  );
}
export function CreativeIntelligence(){
  const {id=''}=useParams();
  const mode=localStorage.getItem('mode')||'BEGINNER';
  const [tab,setTab]=useState('understanding');
  const [selected,setSelected]=useState<string[]>([]);
  const [model,setModel]=useState('');
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  const qc=useQueryClient();
  const sources=useQuery<Source[]>({queryKey:['sources',id],queryFn:()=>api(`/projects/${id}/sources`)});
  const models=useQuery({queryKey:['local-models'],queryFn:()=>api('/ai/models'),retry:false});
  const analyses=useQuery<Analysis[]>({queryKey:['analysis',id],queryFn:()=>api(`/projects/${id}/analysis`)});
  const analysis=useMemo(()=>analyses.data?.find(x=>x.status==='COMPLETED'||x.status==='APPROVED'),[analyses.data]);
  const summary=analysis?.summary;
  async function run(){
    const ids=selected.length?selected:(sources.data||[]).filter(x=>x.extraction_status==='COMPLETED').map(x=>x.id);
    if(!ids.length){setMessage('Extract text from at least one source first.');return;}
    setBusy(true);
    setMessage('Analyzing with local LM Studio...');
    try{
      const result=await api(`/projects/${id}/analysis`,{method:'POST',body:JSON.stringify({source_ids:ids,...(model?{model_id:model}:{})})});
      const report=result.validation_report;
      setMessage('Analysis completed with '+result.model_id+(report?.warnings?.length?' - '+report.warnings.length+' reconciliation warning(s) need review':''));
      qc.invalidateQueries({queryKey:['analysis',id]});
      await qc.invalidateQueries({predicate:q=>['entities'].includes(String(q.queryKey[0]))||['blueprint'].includes(String(q.queryKey[0]))});
    }catch(e){setMessage(String(e))}finally{setBusy(false)}
  }
  async function approveAnalysis(){
    if(!analysis)return;
    await api(`/analysis/${analysis.id}/approve`,{method:'POST'});
    qc.invalidateQueries({queryKey:['analysis',id]});
    setMessage('Analysis approved.');
  }
  async function generate(){
    setBusy(true);
    try{
      const x=await api(`/projects/${id}/blueprint/generate`,{method:'POST'});
      setMessage('Blueprint version '+x.version+' generated - '+x.validation_status+' validation.');
      qc.invalidateQueries({queryKey:['blueprint',id]});
      setTab('blueprint');
    }catch(e){setMessage(String(e))}finally{setBusy(false)}
  }
  const professional=mode==='PROFESSIONAL';
  return (
    <>
      <div className="title-row">
        <div>
          <span className="eyebrow">PHASE 2 - CREATIVE INTELLIGENCE</span>
          <h1>Content understanding</h1>
          <p>Review local analysis, extracted entities, and the Creative Blueprint.</p>
        </div>
        <NavLink className="secondary" to={`/projects/${id}`}><ArrowLeft size={15}/> Project</NavLink>
      </div>
      <div className="intelligence-tabs">
        {[['understanding','Understanding'],['characters','Characters'],['locations','Locations'],['objects','Objects'],['events','Events'],['relationships','Relationships'],['review','Review'],['blueprint','Blueprint']].map(([k,n])=><button className={tab===k?'selected':''} key={k} onClick={()=>setTab(k)}>{n}</button>)}
      </div>
      {message&&<div className="notice">{message}</div>}
      {tab==='understanding'&&(
        <>
          <div className="grid2">
            <section className="panel form-panel">
              <h2><Sparkles size={16}/> Run local analysis</h2>
              <p className="muted">Only extracted text is sent to the configured local LM Studio service.</p>
              <div className="source-select">
                {sources.data?.map(s=><label key={s.id}>
                  <input type="checkbox" checked={selected.includes(s.id)} disabled={s.extraction_status!=='COMPLETED'} onChange={e=>setSelected(e.target.checked?[...selected,s.id]:selected.filter(x=>x!==s.id))}/>
                  <span>{s.source_title||s.file_name}</span>
                  <em>{s.extraction_status}</em>
                </label>)}
              </div>
              {professional&&(
                <label>Available local model
                  <select value={model} onChange={e=>setModel(e.target.value)}>
                    <option value="">Recommended local model</option>
                    {models.data?.models?.map((x:string)=><option key={x}>{x}</option>)}
                  </select>
                </label>
              )}
              <button className="primary" disabled={busy||models.isError} onClick={()=>void run()}>
                <Play size={15}/>{busy?'Working...':'Analyze selected sources'}
              </button>
              {models.isError&&<p className="error-text">LM Studio model listing is unavailable. Check the local provider.</p>}
            </section>
            <section className="panel">
              <h2>Analysis history</h2>
              {analyses.data?.length?analyses.data.map(a=><div className="job-row" key={a.id}>
                <div><b>{a.status + ' - ' + a.model_id}</b><span>{a.id}</span>{a.error_message&&<span>{a.error_message}</span>}</div>
                <span className="badge">{a.status}</span>
              </div>):<div className="empty">No analysis has been run.</div>}
            </section>
          </div>
          {summary&&(
            <section className="panel intelligence-result">
              <div className="panel-head">
                <h2>Content summary</h2>
                <div>
                  {analysis?.status==='COMPLETED'&&<button className="secondary" onClick={()=>void approveAnalysis()}><Check size={14}/> Approve analysis</button>}
                  <button className="primary" disabled={busy||analysis?.status!=='APPROVED'} onClick={()=>void generate()}><GitBranch size={14}/> Generate blueprint</button>
                </div>
              </div>
              <p>{summary.summary}</p>
              <div className="review">
                <span>Language</span><b>{summary.language}</b>
                <span>Classification</span><b>{summary.content_classification}</b>
                <span>Main subject</span><b>{summary.main_subject}</b>
                <span>Genre</span><b>{summary.genre?.map((x:any)=>`${x.value} - ${x.classification}`).join(', ')||'Unresolved'}</b>
                <span>Themes</span><b>{summary.themes?.map((x:any)=>{return x.value + ' - ' + x.classification}).join(', ')||'Unresolved'}</b>
              </div>
              <h3>Unresolved decisions</h3>
              {summary.unresolved_decisions?.length?<ul>{summary.unresolved_decisions.map((x:string,i:number)=><li key={i}>{x}</li>)}</ul>:<p className="muted">None reported.</p>}
            </section>
          )}
        </>
      )}
      {tab==='characters'&&<CategoryCards project={id} kind="characters" title="Characters" professional={professional}/>}
      {tab==='locations'&&<CategoryCards project={id} kind="locations" title="Locations" professional={professional}/>}
      {tab==='objects'&&<CategoryCards project={id} kind="objects" title="Objects & props" professional={professional}/>}
      {tab==='events'&&<CategoryCards project={id} kind="events" title="Narrative events" professional={professional}/>}
      {tab==='relationships'&&<CategoryCards project={id} kind="relationships" title="Entity relationships" professional={professional}/>}
      {tab==='review'&&<ExtractionReviewScreen project={id}/>}
      {tab==='blueprint'&&<Blueprint project={id} professional={professional}/>}
    </>
  );
}

function ExtractionReviewScreen({ project }: { project: string }) {
  const qc = useQueryClient();
  const summary = useQuery({ queryKey: ['extraction-review-summary', project], queryFn: () => api(`/projects/${project}/extraction-review/summary`) });
  if (summary.isLoading) return <section className="panel"><div className="empty">Loading extraction review...</div></section>;
  if (summary.isError) return <section className="panel"><div className="notice error-text">Unable to load extraction review. Check the backend and retry.</div></section>;
  return (
    <section className="panel">
      <div className="panel-head"><div><h2>Extraction review</h2><p className="muted">Review the entities extracted from your source material.</p></div></div>
      <div className="empty">Extraction review content will be displayed here.</div>
    </section>
  );
}

function Blueprint({ project, professional }: { project: string; professional: boolean }) {
  const q = useQuery({ queryKey: ['blueprint', project], queryFn: () => api(`/projects/${project}/blueprint`) });
  if (q.isLoading) return <section className="panel"><div className="empty">Loading blueprint...</div></section>;
  if (q.isError) return <section className="panel"><div className="notice error-text">Could not load the Creative Blueprint.</div></section>;
  const blueprint = q.data?.blueprint;
  const latest = q.data?.versions?.[0];
  async function approve() {
    if (blueprint) await api(`/blueprints/${blueprint.id}/approve`, { method: 'POST' });
    await q.refetch();
  }
  return <section className="panel"><div className="panel-head"><div><h2>Creative Blueprint</h2><p className="muted">Versioned project plan assembled from approved analysis runs.</p></div>{blueprint && blueprint.approval_status !== 'APPROVED' && <button className="primary" onClick={() => void approve()}><Check size={14} /> Approve blueprint</button>}</div>{latest ? <><div className="blueprint-meta"><span className="badge">Version {latest.version}</span><span className="badge">{blueprint?.approval_status || 'Pending review'}</span><span className="badge">{blueprint?.validation_status || 'Not validated'}</span></div>{professional ? <pre className="blueprint-json">{JSON.stringify(latest.payload, null, 2)}</pre> : <div className="blueprint-summary"><h3>{latest.payload?.project?.name || 'Project blueprint'}</h3><p>{latest.payload?.summary || 'No summary available.'}</p><div className="stats"><div className="stat"><b>{latest.payload?.characters?.length || 0}</b><span>Characters</span></div><div className="stat"><b>{latest.payload?.locations?.length || 0}</b><span>Locations</span></div><div className="stat"><b>{latest.payload?.objects?.length || 0}</b><span>Objects</span></div><div className="stat"><b>{latest.payload?.narrative_events?.length || 0}</b><span>Events</span></div></div></div>}</> : <div className="empty">Approve a completed analysis, then generate the first blueprint version.</div>}</section>;
}
