import { useMemo, useState, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { NavLink, useParams, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Check, Edit2, GitBranch, Link2, MapPin, Package, Play, Plus, Sparkles, Trash2, User, X, Zap } from 'lucide-react';
const api=async(path:string,options?:RequestInit)=>{const r=await fetch('/api/v1'+path,{...options,headers:{'Content-Type':'application/json',...(options?.headers||{})}});const text=await r.text();if(!r.ok){let detail='';try{const d=JSON.parse(text).detail;detail=typeof d==='string'?d:Array.isArray(d)?d.map((x:any)=>x.msg||String(x)).join('; '):''}catch{}throw Error(detail||text.slice(0,200)||`Request failed (${r.status} ${r.statusText})`)}return text?JSON.parse(text):null};
const statusClass=(s:string)=>'status-'+String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,'-');
type Source={id:string;file_name:string;source_title:string;extraction_status:string};type Analysis={id:string;status:string;model_id:string;summary?:any;error_message?:string};
// One colour and one icon per record type. The colour is exposed as a CSS variable by the matching class.
const TYPE_STYLE:any={
  CHARACTER:{cls:'type-character',Icon:User,label:'Character'},
  LOCATION:{cls:'type-location',Icon:MapPin,label:'Location'},
  OBJECT:{cls:'type-object',Icon:Package,label:'Object'},
  EVENT:{cls:'type-event',Icon:Zap,label:'Event'},
  RELATIONSHIP:{cls:'type-relationship',Icon:Link2,label:'Relationship'}
};
const KIND_CATEGORY:any={characters:'CHARACTER',locations:'LOCATION',objects:'OBJECT',events:'EVENT',relationships:'RELATIONSHIP'};
const CATEGORY_KIND:any={CHARACTER:'characters',LOCATION:'locations',OBJECT:'objects',EVENT:'events',RELATIONSHIP:'relationships'};
function badgeColor(status:string){
  switch(status){
    case 'APPROVED':return {bg:'rgba(52,199,89,0.14)',border:'rgba(52,199,89,0.4)',text:'var(--success)'};
    case 'REJECTED':return {bg:'rgba(255,59,48,0.12)',border:'rgba(255,59,48,0.35)',text:'var(--danger)'};
    case 'NEEDS_REVIEW':return {bg:'rgba(255,159,10,0.14)',border:'rgba(255,159,10,0.4)',text:'var(--warning)'};
    case 'PENDING_REVIEW':return {bg:'rgba(255,159,10,0.14)',border:'rgba(255,159,10,0.4)',text:'var(--warning)'};
    default:return {bg:'rgba(142,142,147,0.14)',border:'rgba(142,142,147,0.35)',text:'var(--text-secondary)'};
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
function Dialog({open,onClose,title,body,actions,tone='default'}:{open:boolean;onClose:()=>void;title?:string;body?:React.ReactNode;actions?:React.ReactNode;tone?:'default'|'danger'|'success'}){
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
      <div className={`dialog-panel tone-${tone}`} role="dialog" aria-modal="true" aria-label={title} onClick={e=>e.stopPropagation()}>
        {title&&<div className="dialog-head"><div className="dialog-title">{title}</div><button className="dialog-close" aria-label="Close" onClick={onClose}>✕</button></div>}
        {body&&<div className="dialog-body">{body}</div>}
        {actions&&<div className="dialog-actions">{actions}</div>}
      </div>
    </div>,
    document.body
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
      {key:'narrative_role',label:'Role',type:'text'}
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
function keyInfo(category:string,item:any,names:Record<string,string>={}){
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
      ['From',names[item.source_entity_id]||'Unknown'],
      ['To',names[item.target_entity_id]||'Unknown'],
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
  names?:Record<string,string>;
}
function Card({item,category,project,qc,names}:CardProps){
  const [editing,setEditing]=useState(false);
  const [draft,setDraft]=useState<Record<string,string>>({});
  const [note,setNote]=useState('');
  const [busy,setBusy]=useState(false);
  const [alertMsg,setAlertMsg]=useState<string|null>(null);
  const [rejectConfirm,setRejectConfirm]=useState(false);
  const [rejectReason,setRejectReason]=useState('');
  const [deleteConfirm,setDeleteConfirm]=useState(false);
  const style=TYPE_STYLE[category],Icon=style.Icon,label=thumbLabel(category);
  const isRel=category==='RELATIONSHIP';
  const kind=CATEGORY_KIND[category]||category.toLowerCase();
  const from=names?.[item.source_entity_id]||'Unknown',to=names?.[item.target_entity_id]||'Unknown';
  const title=isRel?`${from} → ${to}`:(item.title||item.name);
  const st=statusLabel(item.approval_status||'NEEDS_REVIEW');
  const bc=badgeColor(item.approval_status||'NEEDS_REVIEW');
  const fields=thumbFields(category);
  const info=keyInfo(category,item,names||{});
  let evidence='';
  try{const refs=JSON.parse(item.source_refs_json||'[]');evidence=refs?.[0]?.evidence||refs?.[0]?.quote||''}catch{}
  const endpoint=`/${kind}/${item.id}`;
  const refresh=()=>{qc.invalidateQueries({queryKey:['entities',project]});qc.invalidateQueries({queryKey:['extraction-review',project]});qc.invalidateQueries({queryKey:['extraction-review-summary',project]});};
  const startEdit=()=>{
    const d:Record<string,string>={};
    for(const f of fields)d[f.key]=String(item[f.key]??'');
    setDraft(d);
    setEditing(true);
    setNote('');
  };
  const saveEdit=async()=>{
    setBusy(true);
    try{
      const clean:any={};
      for(const f of fields){if(draft[f.key]!==undefined)clean[f.key]=draft[f.key];}
      await api(endpoint,{method:'PUT',body:JSON.stringify(clean)});
      setEditing(false);
      setNote('Saved.');
      refresh();
    }catch(e){setAlertMsg(String(e));}
    finally{setBusy(false);}
  };
  const approveRecord=async()=>{
    setBusy(true);
    try{
      await api(`/extraction-records/${item.id}/approve`,{method:'POST'});
      setNote('Approved.');
      refresh();
    }catch(e){setAlertMsg(String(e));}
    finally{setBusy(false);}
  };
  const doReject=async()=>{
    setRejectConfirm(false);
    setBusy(true);
    try{
      await api(`/extraction-records/${item.id}/reject`,{method:'POST',body:JSON.stringify({rejection_reason:rejectReason.trim()||null})});
      setRejectReason('');
      setNote('Rejected.');
      refresh();
    }catch(e){setAlertMsg(String(e));}
    finally{setBusy(false);}
  };
  const doDelete=async()=>{
    setDeleteConfirm(false);
    setBusy(true);
    try{
      await api(`/extraction-records/${item.id}`,{method:'DELETE'});
      setNote('Deleted.');
      refresh();
    }catch(e){setAlertMsg(String(e));}
    finally{setBusy(false);}
  };
  const canApprove=item.approval_status!=='APPROVED';
  const canReject=item.approval_status!=='APPROVED'&&item.approval_status!=='REJECTED';
  return (
    <>
    <article className={`entity-thumb ${style.cls}`}>
      <div className="thumb-head">
        <span className="type-icon" title={label}><Icon size={16}/></span>
        <div className="thumb-headtext">
          <div className="thumb-title">{title||`Unnamed ${label.toLowerCase()}`}</div>
          <div className="thumb-meta">{isRel?(item.relationship_type||label):label} · {st}</div>
        </div>
        <button className="btn btn-edit btn-sm" onClick={editing?()=>setEditing(false):startEdit}><Edit2 size={13}/>{editing?'Cancel':'Edit'}</button>
      </div>
      <div className="thumb-body">
        {(note||busy)&&<div className="thumb-note">{busy?'Working…':note}</div>}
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
              <button className="btn btn-cancel btn-sm" onClick={()=>setEditing(false)}>Cancel</button>
              <button className="btn btn-save btn-sm" disabled={busy} onClick={saveEdit}>Save</button>
            </div>
          </>
        ) : (
          <>
            {info.map(([k,v],i)=><div key={i} className="thumb-row"><div className="thumb-k">{k}</div><div className="thumb-v">{v}</div></div>)}
            {!isRel&&item.description&&<div className="thumb-row"><div className="thumb-k">Description</div><div className="thumb-v thumb-desc">{item.description}</div></div>}
            {isRel&&item.evidence&&<div className="thumb-row"><div className="thumb-k">Evidence</div><div className="thumb-v thumb-desc">{item.evidence}</div></div>}
            {evidence&&<div className="thumb-row"><div className="thumb-k">Evidence</div><div className="thumb-v thumb-desc">{evidence}</div></div>}
          </>
        )}
      </div>
      <div className="thumb-foot">
        <div className="thumb-status">
          <span className="thumb-badge" style={{background:bc.bg,border:'1px solid '+bc.border,color:bc.text}}>{st}</span>
          <span className="thumb-conf">{item.confidence?.toFixed(2)||'—'}</span>
        </div>
        <div className="thumb-actions">
          {canApprove&&<button className="btn btn-approve btn-sm" disabled={busy} onClick={approveRecord}><Check size={13}/>Approve</button>}
          {canReject&&<button className="btn btn-reject btn-sm" disabled={busy} onClick={()=>setRejectConfirm(true)}><X size={13}/>Reject</button>}
          <button className="btn btn-delete btn-sm" disabled={busy} onClick={()=>setDeleteConfirm(true)}><Trash2 size={13}/>Delete</button>
        </div>
      </div>
    </article>
    <Dialog open={alertMsg!==null} onClose={()=>setAlertMsg(null)} tone="danger" title="Something went wrong" body={<span className="err">{alertMsg}</span>} actions={[<button key="ok" className="dialog-btn" onClick={()=>setAlertMsg(null)}>OK</button>]} />
    <Dialog open={rejectConfirm} onClose={()=>setRejectConfirm(false)} tone="danger" title={`Reject ${label.toLowerCase()}`} body={[<p key="p">Reject this {label.toLowerCase()}? A rejected record cannot be approved later.</p>,<label key="reason" className="dialog-field">Reason (optional)<textarea value={rejectReason} onChange={e=>setRejectReason(e.target.value)} rows={3}/></label>]} actions={[<button key="cancel" className="dialog-btn" onClick={()=>setRejectConfirm(false)}>Cancel</button>,<button key="reject" className="dialog-btn danger" onClick={doReject}>Reject</button>]} />
    <Dialog open={deleteConfirm} onClose={()=>setDeleteConfirm(false)} tone="danger" title={`Delete ${label.toLowerCase()}`} body={isRel?'Delete this relationship? The two records it connects are kept.':`Delete this ${label.toLowerCase()} permanently? Any relationships linked to it are deleted as well. This cannot be undone.`} actions={[<button key="cancel" className="dialog-btn" onClick={()=>setDeleteConfirm(false)}>Cancel</button>,<button key="delete" className="dialog-btn danger" onClick={doDelete}>Delete</button>]} />
    </>
  );
}
const ADD_FORM={name:'',character_type:'',narrative_role:'',category:'',importance:'',description:'',title:'',narrative_position:'',sequence_number:'',source:'',target:'',relationship_type:'',evidence:''};
function AddRecordDialog({project,kind,options,optionsLoading,nextSequence,onClose,onDone}:{project:string;kind:string;options:{value:string;label:string}[];optionsLoading:boolean;nextSequence:number;onClose:()=>void;onDone:(message:string)=>void}){
  const qc=useQueryClient();
  const [form,setForm]=useState<Record<string,string>>({...ADD_FORM,sequence_number:String(nextSequence)});
  const [err,setErr]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const style=TYPE_STYLE[KIND_CATEGORY[kind]],Icon=style.Icon,label=style.label;
  const set=(key:string)=>(e:any)=>setForm({...form,[key]:e.target.value});
  const trimmed=(key:string)=>String(form[key]||'').trim();
  const fields:any[][]=kind==='characters'?[['name','Name','text'],['character_type','Type','text'],['narrative_role','Narrative role','text']]
    :kind==='locations'?[['name','Name','text'],['category','Category','text'],['description','Description','textarea']]
    :kind==='objects'?[['name','Name','text'],['category','Category','text'],['importance','Importance','text'],['description','Description','textarea']]
    :kind==='events'?[['title','Title','text'],['sequence_number','Order in story','text'],['importance','Importance','text'],['narrative_position','Story position','text'],['description','Description','textarea']]
    :[['relationship_type','Relationship','text'],['description','Description','textarea'],['evidence','Evidence','textarea']];
  const pick=(key:string)=>{const v=form[key];return {type:v.slice(0,v.indexOf(':')),id:v.slice(v.indexOf(':')+1)};};
  const submit=async()=>{
    const required=kind==='events'?trimmed('title'):kind==='relationships'?trimmed('relationship_type'):trimmed('name');
    if(!required){setErr(kind==='relationships'?'Please say what the relationship is.':'Please enter a name.');return;}
    if(kind==='relationships'&&(!form.source||!form.target)){setErr('Please choose both ends of the relationship.');return;}
    if(kind==='relationships'&&form.source===form.target){setErr('A relationship needs two different records.');return;}
    setBusy(true);
    setErr(null);
    try{
      const created:any=await api(`/projects/${project}/${kind}`,{method:'POST',body:JSON.stringify(
        kind==='characters'?{name:required,category:trimmed('narrative_role')||'unknown',attributes:{},source_refs:[]}
        :kind==='events'?{sequence_number:Number(form.sequence_number)||nextSequence,title:required,description:trimmed('description'),importance:trimmed('importance')||'unknown',narrative_position:trimmed('narrative_position')||'unknown'}
        :kind==='relationships'?{source_entity_type:pick('source').type,source_entity_id:pick('source').id,target_entity_type:pick('target').type,target_entity_id:pick('target').id,relationship_type:required,description:trimmed('description'),evidence:trimmed('evidence')}
        :{name:required,category:trimmed('category')||(kind==='objects'?'other':'unknown'),description:trimmed('description'),attributes:{},source_refs:[]})});
      // The create endpoints accept a name only; the remaining fields are saved straight away with an edit.
      if(kind==='characters'&&trimmed('character_type'))await api(`/characters/${created.id}`,{method:'PUT',body:JSON.stringify({character_type:trimmed('character_type'),approval_status:'USER_CREATED'})});
      if(kind==='objects'&&trimmed('importance'))await api(`/objects/${created.id}`,{method:'PUT',body:JSON.stringify({importance:trimmed('importance'),approval_status:'USER_CREATED'})});
      await qc.invalidateQueries({queryKey:['entities',project]});
      await qc.invalidateQueries({queryKey:['extraction-review',project]});
      await qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
      onDone(`${label} "${required}" added.`);
    }catch(e){setErr(String(e));}
    finally{setBusy(false);}
  };
  return (
    <Dialog open onClose={onClose} title={`Add ${label}`} body={
      <div className="dialog-form">
        {kind==='relationships'&&['source','target'].map((key,i)=><label key={key} className="dialog-field">{i?'To':'From'}
          <select value={form[key]} onChange={set(key)}>
            <option value="">{optionsLoading?'Loading records…':'Choose a record'}</option>
            {options.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>)}
        {fields.map(([key,text,type])=><label key={key} className="dialog-field">{text}
          {type==='textarea'?<textarea value={form[key]} onChange={set(key)} rows={3}/>:<input value={form[key]} onChange={set(key)}/>}
        </label>)}
        {err&&<div className="dialog-error">{err}</div>}
        <div className="dialog-hint">New records are saved to this project only. Nothing is sent to the AI model.</div>
      </div>
    } actions={[<button key="cancel" className="dialog-btn" onClick={onClose}>Cancel</button>,<button key="save" className={`dialog-btn type-button ${style.cls}`} disabled={busy} onClick={submit}><Icon size={14}/>{busy?'Saving…':`Add ${label}`}</button>]} />
  );
}
function CategoryCards({project,kind,title,professional}:{project:string;kind:'characters'|'locations'|'objects'|'events'|'relationships';title:string;professional:boolean}){
  const qc=useQueryClient();
  const style=TYPE_STYLE[KIND_CATEGORY[kind]],Icon=style.Icon,singular=style.label;
  const q=useQuery({queryKey:['entities',project,kind],queryFn:()=>api(`/projects/${project}/${kind}`)});
  // Relationship cards show the names of the two records they connect, so those lists are needed on that tab only.
  const needNames=kind==='relationships';
  const listQuery=(k:string)=>({queryKey:['entities',project,k],queryFn:()=>api(`/projects/${project}/${k}`),enabled:needNames});
  const chars=useQuery(listQuery('characters')),locs=useQuery(listQuery('locations')),objs=useQuery(listQuery('objects')),evs=useQuery(listQuery('events'));
  const names:Record<string,string>={};
  const options:{value:string;label:string}[]=[];
  for(const [type,plural,list] of [['CHARACTER','Character',chars],['LOCATION','Location',locs],['OBJECT','Object',objs],['EVENT','Event',evs]] as const){
    for(const x of (Array.isArray(list.data)?list.data:[])){
      const name=x.name||x.title||'Unnamed';
      names[x.id]=name;
      options.push({value:`${type}:${x.id}`,label:`${plural}: ${name}`});
    }
  }
  const [note,setNote]=useState('');
  const [aaConfirm,setAaConfirm]=useState(false);
  const [aaResults,setAaResults]=useState<any|null>(null);
  const [aaError,setAaError]=useState<string|null>(null);
  const [addOpen,setAddOpen]=useState(false);
  const pendingCount=q.data?Array.isArray(q.data)?q.data.filter((x:any)=>['PENDING_REVIEW','NEEDS_REVIEW'].includes(x.approval_status)).length:(q.data.items||[]).filter((x:any)=>['PENDING_REVIEW','NEEDS_REVIEW'].includes(x.approval_status)).length:0;
  const items=q.data?Array.isArray(q.data)?q.data:(q.data.items||[]):[];
  const nextSequence=items.reduce((m:number,x:any)=>Math.max(m,Number(x.sequence_number)||0),0)+1;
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
      await qc.invalidateQueries({queryKey:['entities',project]});
      await qc.invalidateQueries({queryKey:['extraction-review',project]});
      await qc.invalidateQueries({queryKey:['extraction-review-summary',project]});
      setAaResults(results);
      setNote('Approve all finished.');
    }catch(e:any){setAaError(String(e));}
  };
  const openApproveAll=()=>{
    if(pendingCount===0){
      setAaError('There are no pending records to approve in this tab.');
      return;
    }
    setAaConfirm(true);
  };
  if(q.isLoading)return <section className="panel"><div className="empty">{'Loading ' + title.toLowerCase() + '...'}</div></section>;
  if(q.isError)return <section className="panel"><div className="notice error-text">{'Could not load ' + title.toLowerCase() + '.'}</div></section>;
  const failed=aaResults?aaResults.failed.length:0;
  return (
    <>
    <section className={`panel category-panel ${style.cls}`}>
      <div className="panel-head category-head">
        <div className="category-title">
          <span className="type-icon type-icon-lg"><Icon size={20}/></span>
          <div>
            <h2>{title}</h2>
            <p className="muted">Add records yourself, edit what the analysis found, and approve or delete each one.</p>
          </div>
        </div>
        <div className="category-actions">
          <span className="badge">{items.length} records</span>
          {pendingCount>0 && <span className="badge badge-pending">{pendingCount} pending</span>}
          <button className="btn btn-type" onClick={()=>setAddOpen(true)}><Plus size={14}/>Add {singular}</button>
          <button className="btn btn-approve" onClick={openApproveAll}><Check size={14}/>Approve All</button>
        </div>
      </div>
      {note&&<div className="thumb-note category-note">{note}</div>}
      {items.length===0 ? (
        <div className="empty">{'No ' + title.toLowerCase() + ' yet. Run an analysis, or add one yourself with "Add ' + singular + '".'}</div>
      ) : (
        <div className="entity-thumb-grid">
          {items.map((item:any)=>(
            <Card key={item.id} item={item} category={KIND_CATEGORY[kind]} project={project} qc={qc} names={names} />
          ))}
        </div>
      )}
    </section>
    <Dialog open={aaError!==null} onClose={()=>setAaError(null)} tone="danger" title="Approve all" body={<span className="err">{aaError}</span>} actions={[<button key="ok" className="dialog-btn" onClick={()=>setAaError(null)}>OK</button>]} />
    <Dialog open={aaConfirm} onClose={()=>setAaConfirm(false)} title="Approve all" body={`Approve all ${pendingCount} pending records in ${title.toLowerCase()}?`} actions={[<button key="cancel" className="dialog-btn" onClick={()=>setAaConfirm(false)}>Cancel</button>,<button key="approve" className="dialog-btn success" onClick={runApproveAll}><Check size={14}/>Approve All</button>]} />
    {aaResults&&<Dialog open onClose={()=>setAaResults(null)} tone={failed?'danger':'success'} title={failed?'Approve all finished with problems':'All done'} body={[<div key="a" className="dialog-row"><b>Approved</b><span className="ok">{aaResults.approved.length}</span></div>,<div key="b" className="dialog-row"><b>Already handled</b><span>{aaResults.already.length}</span></div>,<div key="d" className="dialog-row"><b>Failed</b><span className="err">{failed}</span></div>,failed>0&&<div key="e" className="dialog-hint">Not approved: {aaResults.failed.map((f:any)=>`${f.name} (${f.error})`).join('; ')}</div>]} actions={[<button key="close" className={`dialog-btn ${failed?'':'success'}`} onClick={()=>setAaResults(null)}>Close</button>]} />}
    {addOpen&&<AddRecordDialog project={project} kind={kind} options={options} optionsLoading={needNames&&(chars.isLoading||locs.isLoading||objs.isLoading||evs.isLoading)} nextSequence={nextSequence} onClose={()=>setAddOpen(false)} onDone={m=>{setAddOpen(false);setNote(m)}}/>}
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
        {[['understanding','Understanding'],['characters','Characters'],['locations','Locations'],['objects','Objects'],['events','Events'],['relationships','Relationships'],['review','Review'],['blueprint','Blueprint']].map(([k,n])=>{const entityType=TYPE_STYLE[KIND_CATEGORY[k]];return <button className={`tab-type ${entityType?entityType.cls:'type-default'}${tab===k?' selected':''}`} key={k} onClick={()=>setTab(k)}>{entityType&&<entityType.Icon size={14}/>}{n}</button>})}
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
                <span className={'badge '+statusClass(a.status)}>{a.status}</span>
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
  return <section className="panel"><div className="panel-head"><div><h2>Creative Blueprint</h2><p className="muted">Versioned project plan assembled from approved analysis runs.</p></div>{blueprint && blueprint.approval_status !== 'APPROVED' && <button className="primary" onClick={() => void approve()}><Check size={14} /> Approve blueprint</button>}</div>{latest ? <><div className="blueprint-meta"><span className="badge">Version {latest.version}</span><span className={'badge '+statusClass(blueprint?.approval_status || 'Pending review')}>{blueprint?.approval_status || 'Pending review'}</span><span className={'badge '+statusClass(blueprint?.validation_status || 'Not validated')}>{blueprint?.validation_status || 'Not validated'}</span></div>{professional ? <pre className="blueprint-json">{JSON.stringify(latest.payload, null, 2)}</pre> : <div className="blueprint-summary"><h3>{latest.payload?.project?.name || 'Project blueprint'}</h3><p>{latest.payload?.summary || 'No summary available.'}</p><div className="stats"><div className="stat"><b>{latest.payload?.characters?.length || 0}</b><span>Characters</span></div><div className="stat"><b>{latest.payload?.locations?.length || 0}</b><span>Locations</span></div><div className="stat"><b>{latest.payload?.objects?.length || 0}</b><span>Objects</span></div><div className="stat"><b>{latest.payload?.narrative_events?.length || 0}</b><span>Events</span></div></div></div>}</> : <div className="empty">Approve a completed analysis, then generate the first blueprint version.</div>}</section>;
}
