import { useMemo, useState, useEffect, useCallback } from 'react';
import { NavLink, useParams, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Check, GitBranch, Play, Sparkles } from 'lucide-react';
const api=async(path:string,options?:RequestInit)=>{const r=await fetch('/api/v1'+path,{...options,headers:{'Content-Type':'application/json',...(options?.headers||{})}});if(!r.ok)throw Error((await r.json()).detail||r.statusText);return r.json();}
type Source={id:string;file_name:string;source_title:string;extraction_status:string};type Analysis={id:string;status:string;model_id:string;summary?:any;error_message?:string};
function LinearGradient(colors: string[], direction='to bottom right'){
  const colorStops=colors.map((c,i)=>`${c} ${i/(colors.length-1)*100}%`).join(',');
  return `linear-gradient(${direction},${colorStops})`;
}
export function CreativeIntelligence(){const {id=''}=useParams(),mode=localStorage.getItem('mode')||'BEGINNER',[tab,setTab]=useState('understanding'),[selected,setSelected]=useState<string[]>([]),[model,setModel]=useState(''),[busy,setBusy]=useState(false),[message,setMessage]=useState('');const qc=useQueryClient();const sources=useQuery<Source[]>({queryKey:['sources',id],queryFn:()=>api(`/projects/${id}/sources`)});const models=useQuery({queryKey:['local-models'],queryFn:()=>api('/ai/models'),retry:false});const analyses=useQuery<Analysis[]>({queryKey:['analysis',id],queryFn:()=>api(`/projects/${id}/analysis`)});const analysis=useMemo(()=>analyses.data?.find(x=>x.status==='COMPLETED'||x.status==='APPROVED'),[analyses.data]);const summary=analysis?.summary;async function run(){const ids=selected.length?selected:(sources.data||[]).filter(x=>x.extraction_status==='COMPLETED').map(x=>x.id);if(!ids.length){setMessage('Extract text from at least one source first.');return}setBusy(true);setMessage('Analyzing with local LM Studio…');try{const result=await api(`/projects/${id}/analysis`,{method:'POST',body:JSON.stringify({source_ids:ids,...(model?{model_id:model}:{})})});const report=result.validation_report;setMessage(`Analysis completed with ${result.model_id}${report?.warnings?.length?` · ${report.warnings.length} reconciliation warning(s) need review`:''}`);qc.invalidateQueries({queryKey:['analysis',id]});await qc.invalidateQueries({predicate:q=>['entities'].includes(String(q.queryKey[0]))||['blueprint'].includes(String(q.queryKey[0]))})}catch(e){setMessage(String(e))}finally{setBusy(false)}}async function approveAnalysis(){if(!analysis)return;await api(`/analysis/${analysis.id}/approve`,{method:'POST'});qc.invalidateQueries({queryKey:['analysis',id]});setMessage('Analysis approved.')}async function generate(){setBusy(true);try{const x=await api(`/projects/${id}/blueprint/generate`,{method:'POST'});setMessage(`Blueprint version ${x.version} generated · ${x.validation_status} validation.`);qc.invalidateQueries({queryKey:['blueprint',id]});setTab('blueprint')}catch(e){setMessage(String(e))}finally{setBusy(false)}}const professional=mode==='PROFESSIONAL';return <><div className="title-row"><div><span className="eyebrow">PHASE 2 · CREATIVE INTELLIGENCE</span><h1>Content understanding</h1><p>Review local analysis, extracted entities, and the Creative Blueprint.</p></div><NavLink className="secondary" to={`/projects/${id}`}><ArrowLeft size={15}/> Project</NavLink></div><div className="intelligence-tabs">{[['understanding','Understanding'],['characters','Characters'],['locations','Locations'],['objects','Objects'],['events','Events'],['relationships','Relationships'],['review','Review'],['blueprint','Blueprint']].map(([k,n])=><button className={tab===k?'selected':''} key={k} onClick={()=>setTab(k)}>{n}</button>)}</div>{message&&<div className="notice">{message}</div>}{tab==='understanding'&&<><div className="grid2"><section className="panel form-panel"><h2><Sparkles size={16}/> Run local analysis</h2><p className="muted">Only extracted text is sent to the configured local LM Studio service.</p><div className="source-select">{sources.data?.map(s=><label key={s.id}><input type="checkbox" checked={selected.includes(s.id)} disabled={s.extraction_status!=='COMPLETED'} onChange={e=>setSelected(e.target.checked?[...selected,s.id]:selected.filter(x=>x!==s.id))}/><span>{s.source_title||s.file_name}</span><em>{s.extraction_status}</em></label>)}</div>{professional&&<label>Available local model<select value={model} onChange={e=>setModel(e.target.value)}><option value="">Recommended local model</option>{models.data?.models?.map((x:string)=><option key={x}>{x}</option>)}</select></label>}<button className="primary" disabled={busy||models.isError} onClick={()=>void run()}><Play size={15}/>{busy?'Working…':'Analyze selected sources'}</button>{models.isError&&<p className="error-text">LM Studio model listing is unavailable. Check the local provider.</p>}</section><section className="panel"><h2>Analysis history</h2>{analyses.data?.length?analyses.data.map(a=><div className="job-row" key={a.id}><div><b>{a.status} · {a.model_id}</b><span>{a.id}</span>{a.error_message&&<span>{a.error_message}</span>}</div><span className="badge">{a.status}</span></div>):<div className="empty">No analysis has been run.</div>}</section></div>{summary&&<section className="panel intelligence-result"><div className="panel-head"><h2>Content summary</h2><div>{analysis?.status==='COMPLETED'&&<button className="secondary" onClick={()=>void approveAnalysis()}><Check size={14}/> Approve analysis</button>} <button className="primary" disabled={busy||analysis?.status!=='APPROVED'} onClick={()=>void generate()}><GitBranch size={14}/> Generate blueprint</button></div></div><p>{summary.summary}</p><div className="review"><span>Language</span><b>{summary.language}</b><span>Classification</span><b>{summary.content_classification}</b><span>Main subject</span><b>{summary.main_subject}</b><span>Genre</span><b>{summary.genre?.map((x:any)=>`${x.value} · ${x.classification}`).join(', ')||'Unresolved'}</b><span>Themes</span><b>{summary.themes?.map((x:any)=>`${x.value} · ${x.classification}`).join(', ')||'Unresolved'}</b></div><h3>Unresolved decisions</h3>{summary.unresolved_decisions?.length?<ul>{summary.unresolved_decisions.map((x:string,i:number)=><li key={i}>{x}</li>)}</ul>:<p className="muted">None reported.</p>}</section>}</>}{tab==='characters'&&<EntityList project={id} kind="characters" title="Characters" professional={professional}/>}{tab==='locations'&&<EntityList project={id} kind="locations" title="Locations" professional={professional}/>}{tab==='objects'&&<EntityList project={id} kind="objects" title="Objects & props" professional={professional}/>}{tab==='events'&&<EntityList project={id} kind="events" title="Narrative events" professional={professional}/>}{tab==='relationships'&&<EntityList project={id} kind="relationships" title="Entity relationships" professional={professional}/>}{tab==='review'&&<ExtractionReviewScreen project={id}/>}{tab==='blueprint'&&<Blueprint project={id} professional={professional}/> }</>}function ExtractionReviewScreen({project}:{project:string}){
  const qc=useQueryClient();
  const [category,setCategory]=useState<'CHARACTER'|'LOCATION'|'OBJECT'|'EVENT'|'RELATIONSHIP'|''>('');
  const [status,setStatus]=useState<'APPROVED'|'PENDING_REVIEW'|'NEEDS_REVIEW'|'REJECTED'|''>('');
  const [viewMode,setViewMode]=useState<'grid'|'list'>('grid');
  const [expandedIds,setExpandedIds]=useState<Set<string>>(new Set());
  const [selectedIds,setSelectedIds]=useState<Set<string>>(new Set());
  const summary=useQuery({queryKey:['extraction-review-summary',project],queryFn:()=>api(`/projects/${project}/extraction-review/summary`)});
  const query=new URLSearchParams();
  if(category)query.set('category',category);
  if(status)query.set('status',status);
  const list=useQuery({queryKey:['extraction-review',project,category,status],queryFn:()=>api(`/projects/${project}/extraction-review${query.size?`?${query.toString()}`:''}`)});
  async function approveSingle(id:string){
    try{
      await api(`/extraction-records/${id}/approve`,{method:'POST'});
      await Promise.all([qc.invalidateQueries({queryKey:['extraction-review',project]}),qc.invalidateQueries({queryKey:['extraction-review-summary',project]})]);
    }catch(e){window.alert(String(e))}
  }
  async function rejectSingle(id:string,reason?:string){
    if(!window.confirm(reason?`Reject this record with reason: "${reason}"?`:('Reject this extraction record?')))return;
    try{
      await api(`/extraction-records/${id}/reject`,{method:'POST',body:JSON.stringify({rejection_reason:reason})});
      await Promise.all([qc.invalidateQueries({queryKey:['extraction-review',project]}),qc.invalidateQueries({queryKey:['extraction-review-summary',project]})]);
    }catch(e){window.alert(String(e))}
  }
  async function executeApproveAll(){
    try{
      const result=await api(`/projects/${project}/extraction-review/approve-all/confirm`,{method:'POST'});
      await Promise.all([qc.invalidateQueries({queryKey:['extraction-review',project]}),qc.invalidateQueries({queryKey:['extraction-review-summary',project]})]);
      const {successfully_approved,already_approved,blocked,failed}=result;
      let msgs=[];
      if(successfully_approved&&successfully_approved.length)msgs.push(`Successfully approved: ${successfully_approved.length} records`);
      if(already_approved&&already_approved.length)msgs.push(`Already approved: ${already_approved.length} records`);
      if(blocked&&blocked.length)msgs.push(`Blocked: ${blocked.length} records${blocked.map((b:any)=>` • ${b.reason}`).join('')}`);
      if(failed&&failed.length)msgs.push(`Failed: ${failed.length} records${failed.map((f:any)=>` • ${f.error}`).join('')}`);
      window.alert(msgs.join('\n')||'Approval complete.');
      return true;
    }catch(e){window.alert(String(e));return false}
  }
  function cardImage(kind:string,record:any){
    const placeholders={
      CHARACTER:'👤',
      LOCATION:'📍',
      OBJECT:'📦',
      EVENT:'⚡',
      RELATIONSHIP:'🔗'
    };
    return placeholders[kind]||'📐';
  }
  function cardSubtitle(kind:string,record:any){
    switch(kind){
      case 'CHARACTER':return `Type: ${record.character_type||'unknown'} | Confidence: ${record.confidence?.toFixed(2)||'—'}`;
      case 'LOCATION':return `Category: ${record.category||'unknown'} | Confidence: ${record.confidence?.toFixed(2)||'—'}`;
      case 'OBJECT':return `Category: ${record.category||'other'} | Confidence: ${record.confidence?.toFixed(2)||'—'}`;
      case 'EVENT':return `Type: ${record.importance||'unknown'} | Confidence: ${record.confidence?.toFixed(2)||'—'}`;
      case 'RELATIONSHIP':return `Type: ${record.relationship_type||'—'} | Confidence: ${record.confidence?.toFixed(2)||'—'}`;
      default:return '';
    }
  }
  function approvalStatusBadge(status:string,kind:string){
    const statuses={
      APPROVED:{bg:'rgba(34,197,94,0.2)',border:'rgba(34,197,94,0.5)',label:'Approved'},
      PENDING_REVIEW:{bg:'rgba(236,72,61,0.2)',border:'rgba(236,72,61,0.5)',label:'Pending Review'},
      NEEDS_REVIEW:{bg:'rgba(245,158,11,0.2)',border:'rgba(245,158,11,0.5)',label:'Needs Review'},
      REJECTED:{bg:'rgba(118,118,131,0.2)',border:'rgba(118,118,131,0.5)',label:'Rejected'}
    };
    const s=statuses[status]||statuses.PENDING_REVIEW;
    return `<span style="background:${s.bg};border:1px solid ${s.border};color:${s.label};padding:2px 6px;border-radius:10px;font-size:11px;font-weight:600;">${s.label}</span>`;
  }
  if(summary.isError||list.isError){return <div className="notice error-text">Unable to load extraction review records. Check the backend and retry.</div>;}
  const exSummary=summary.data;
  // Compute per-category pending counts from the list data
  const listItems=list.data?.items||[];
  const categoryCounts={};
  ['CHARACTER','LOCATION','OBJECT','EVENT','RELATIONSHIP'].forEach(k=>{
    const items=listItems.filter((i:any)=>i.kind===k);
    const pending=items.filter(i=>['PENDING_REVIEW','NEEDS_REVIEW'].includes(i.approval_status)).length;
    categoryCounts[k]={total:items.length,pending:pending,approved:items.filter(i=>i.approval_status=='APPROVED').length,rejected:items.filter(i=>i.approval_status=='REJECTED').length};
  });
  const totalExtracted=Object.values(categoryCounts).reduce((sum,c)=>sum+c.total,0);
  const totalApproved=Object.values(categoryCounts).reduce((sum,c)=>sum+c.approved,0);
  const totalPending=Object.values(categoryCounts).reduce((sum,c)=>sum+c.pending,0);
  const totalRejected=Object.values(categoryCounts).reduce((sum,c)=>sum+c.rejected,0);
  const needsAttention=totalPending+totalRejected;
  // Tab pending counts
  const tabCounts={
    CHARACTER:categoryCounts.CHARACTER?.pending||0,
    LOCATION:categoryCounts.LOCATION?.pending||0,
    OBJECT:categoryCounts.OBJECT?.pending||0,
    EVENT:categoryCounts.EVENT?.pending||0,
    RELATIONSHIP:categoryCounts.RELATIONSHIP?.pending||0
  };
  return <section className="panel">
    <div className="panel-head">
      <div className="extraction-summary">
        <div style={{width:'80px;height:80px',borderRadius:12,display:'flex',alignItems:'center',justifyContent:'center',marginBottom:8,flexShrink:0}>
          <div style={{width: '32px', height: '32px', borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'white', fontWeight: 'bold', fontSize: '20px'}}>👤</div>
          <div>
            <div style={{fontSize:'12px',color:'#64748b'}}>Characters</div>
            <div style={{fontSize:'20px',fontWeight:700}}>{exSummary.characters?.total||0}</div>
          </div>
        </div>
        <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:8,flexShrink:0,background:LinearGradient(['#10b981','059669'])}}>
          <div style={{width: '32px', height: '32px', borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'white', fontWeight: 'bold', fontSize: '20px'}}>📍</div>
          <div>
            <div style={{fontSize:'12px',color:'#64748b'}}>Locations</div>
            <div style={{fontSize:'20px',fontWeight:700}}>{exSummary.locations?.total||0}</div>
          </div>
        </div>
        <div style={{width:'80px;height:80px',borderRadius:12,display:'flex',alignItems:'center',justifyContent:'center',marginBottom:8,flexShrink:0,background:LinearGradient(['#8b5cf6','7c3aed'])}}>
          <div style={{width:'32px;height:32px',borderRadius:8,display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'20px'}}>📦</div>
        </div>
        <div style={{flex:1,paddingLeft:12}}>
          <div style={{fontSize:'12px',color:'#64748b'}}>Objects</div>
          <div style={{fontSize:'20px',fontWeight:700}}>{exSummary.objects?.total||0}</div>
        </div>
        <div style={{width:'80px;height:80px',borderRadius:12,display:'flex',alignItems:'center',justifyContent:'center',marginBottom:8,flexShrink:0,background:LinearGradient(['#f97316','ef4444'])}}>
          <div style={{width:'32px;height:32px',borderRadius:8,display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'20px'}}>⚡</div>
        </div>
        <div style={{flex:1,paddingLeft:12}}>
          <div style={{fontSize:'12px',color:'#64748b'}}>Events</div>
          <div style={{fontSize:'20px',fontWeight:700}}>{exSummary.events?.total||0}</div>
        </div>
        <div style={{width:'80px;height:80px',borderRadius:12,display:'flex',alignItems:'center',justifyContent:'center',marginBottom:8,flexShrink:0,background:LinearGradient(['#139926','14f195'])}}>
          <div style={{width:'32px;height:32px',borderRadius:8,display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'20px'}}>🔗</div>
        </div>
        <div style={{flex:1,paddingLeft:12}}>
          <div style={{fontSize:'12px',color:'#64748b'}}>Relationships</div>
          <div style={{fontSize:'20px',fontWeight:700}}>{exSummary.relationships?.total||0}</div>
        </div>
      </div>
      <div style={{textAlign:'right',marginTop:12}}>
        <span style={{marginRight:16,fontSize:'12px',color:'#64748b'}}>Total:</span>
        <span style={{fontWeight:700,fontSize:'14px'}}>{totalExtracted}</span>
        <span style={{marginLeft:16,fontSize:'12px',color:'#64748b'}}>Approved:</span>
        <span style={{color:'#22c55e',fontWeight:700}}>{totalApproved}</span>
        <span style={{marginLeft:16,fontSize:'12px',color:'#64748b'}}>Pending:</span>
        <span style={{color:'#eab308',fontWeight:700}}>{totalPending}</span>
        <span style={{marginLeft:16,fontSize:'12px',color:'#64748b'}}>Rejected:</span>
        <span style={{color:'#ef4444',fontWeight:700}}>{totalRejected}</span>
        {needsAttention>0&&<span style={{marginLeft:16,fontSize:'12px',color:'#f87171'}}>• {needsAttention} requiring attention</span>}
      </div>
    </div>
    <div className="category-nav" style={{display:'flex',gap:8,margin:'20px 0',flexWrap:'wrap',justifyContent:'flex-start'}}>
      ['CHARACTER','LOCATION','OBJECT','EVENT','RELATIONSHIP'].map(k=>{
        const c=categoryCounts[k]||{total:0,pending:0,approved:0,rejected:0};
        return (
          <button
            key={k}
            className={tab===k?'category-tab-selected':'category-tab'}
            onClick={()=>setCategory(k)}
            style={{
              padding:'8px 14px',
              fontSize:'13px',
              fontWeight:500,
              borderRadius:20,
              border:tab===k?'solid 2px #3b82f6':'solid 1px #e2e8f0',
              background:tab===k?'#e2e8f0':'transparent',
              color:tab===k?'#1e293b':'#64748b',
              cursor:'pointer',
              transition:'all 0.2s'
            }}
          >
            {k}
            {tab===k&&c.pending>0&&<span style={{marginLeft:4,background:'#f87171',color:'white',padding:2px 6px,borderRadius:10,fontSize:'10px'}}>·{c.pending}</span>}
          </button>
        );
      })
    </div>
    <div className="review-filters" style={{display:'flex',gap:12,alignItems:'center',margin:'12px 0'}}>
      <label style={{marginRight:8,fontSize:'12px',color:'#64748b'}}>Category
        <select
          value={category||''}
          onChange={e=>setCategory(e.target.value||'' as any)}
          style={{padding:'6px 12px',borderRadius:6,border:'1px solid #cbd5e1'}}
        >
          <option value="">All categories</option>
          {['CHARACTER','LOCATION','OBJECT','EVENT','RELATIONSHIP'].map(x=><option key={x} value={x}>{x}</option>)}
        </select>
      </label>
      <label style={{marginRight:8,fontSize:'12px',color:'#64748b'}}>Status
        <select
          value={status||''}
          onChange={e=>setStatus(e.target.value||'' as any)}
          style={{padding:'6px 12px',borderRadius:6,border:'1px solid #cbd5e1'}}
        >
          <option value="">All statuses</option>
          {['NEEDS_REVIEW','PENDING_REVIEW','APPROVED','REJECTED'].map(x=><option key={x} value={x}>{x}</option>)}
        </select>
      </label>
      <label style={{marginRight:8,fontSize:'12px',color:'#64748b'}}>View
        <select
          value={viewMode}
          onChange={e=>setViewMode(e.target.value as any)}
          style={{padding:'6px 12px',borderRadius:6,border:'1px solid #cbd5e1'}}
        >
          <option value="grid">Grid (3-4 columns desktop)</option>
          <option value="list">List view</option>
        </select>
      </label>
      <button
        className="primary"
        style={{marginLeft:12,padding:'8px 16px',fontWeight:600}}
        onClick={()=>executeApproveAll()}
      >
        Approve All
      </button>
    </div>
    {list.isLoading?<div className="empty">Loading extraction records…</div>:
    list.data?.items?.length?(
      <div className="extraction-cards" style={{display:`${viewMode==='grid'}?'grid':'',gridTemplateColumns:`${viewMode==='grid'?'repeat(auto-fit,minmax(280px,1fr))': '1fr'}`,gap:16,maxWidth:'100%'}}>
        {list.data.items.map((item:any)=>
          <ExtractionCard
            key={`${item.kind}-${item.id}`}
            item={item}
            category={item.kind}
            isExpanded={expandedIds.has(item.id)}
            onToggleExpand={id=>setExpandedIds(prev=>prev.has(id)?new Set(prev.delete(id)):new Set(prev).add(id))}
            onApprove=()=>approveSingle(item.id)
            onReject=()=>rejectSingle(item.id)
            onEdit=()=>{window.alert('Edit functionality would open edit panel')}
          />
        )}
      </div>
    ):<div className="empty">No extraction records match these filters.</div>}
  </section>
}

// Extraction Card Component
interface ExtractionCardProps{
  item:any;
  category:'CHARACTER'|'LOCATION'|'OBJECT'|'EVENT'|'RELATIONSHIP';
  isExpanded:boolean;
  onToggleExpand:(id:string)=>void;
  onApprove:()=>void;
  onReject:()=>void;
  onEdit?:()=>void;
}

function ExtractionCard({item,category,isExpanded,onToggleExpand,onApprove,onReject,onEdit}:ExtractionCardProps){
  const name=item.name||item.title||(item.source_entity_type&&item.target_entity_type?`${item.source_entity_type}→${item.relationship_type}→${item.target_entity_type}`:'Relationship');
  const confidence=item.confidence||0;
  const subtitle=cardSubtitle(category,item);
  const statusBadge=approvalStatusBadge(item.approval_status,category);
  const pending=item.approval_status!=='APPROVED'&&item.approval_status!=='REJECTED';
  const expanded=isExpanded;
  // Render card content based on category
  const cardBody=()=>{switch(category){
    case 'CHARACTER':{
      const rec=item;
      return (
        <div style={{padding:16,background:expanded?'#f8fafc':'#fff',borderRadius:12,border:'1px solid #e2e8f0',boxShadow:expanded?'0 4px 12px rgba(0,0,0,0.08)':'0 1px 3px rgba(0,0,0,0.05)',transition:'all 0.2s'}}>
          <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:12}}>
            <div style={{width:48,height:48,borderRadius:8,background:LinearGradient(['#3b82f6','1d4ed8']),display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'18px'}}>👤</div>
            <div>
              <div style={{fontWeight:600,fontSize:14}}>{rec.name||'Unnamed Character'}</div>
              <div style={{fontSize:11,color:#64748b}}>{rec.character_type||'unknown'} · {rec.approval_status}</div>
            </div>
          </div>
          <div style={{fontSize:12,color:#64748b,marginBottom:8}}>{subtitle}</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:8}}>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Approval:</div>
              <div>{statusBadge}</div>
            </div>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Confidence:</div>
              <div>{confidence.toFixed(2)}</div>
            </div>
          </div>
          {expanded&&<div style={{marginTop:12,paddingTop:12,borderTop:'1px solid #e2e8f0'}}>
            <details style={{fontSize:13,lineHeight:1.6}}>
              <summary style={{fontWeight:600,cursor:'pointer'}}>
                Expanded Details
              </summary>
              <div>
                <div style={{marginBottom:8}}><b>Character ID:</b> {rec.id||'—'}</div>
                <div style={{marginBottom:8}}><b>Name:</b> {rec.name||'—'}</div>
                <div style={{marginBottom:8}}><b>Narrative Role:</b> {rec.narrative_role||'—'}</div>
                <div style={{marginBottom:8}}><b>Character Type:</b> {rec.character_type||'—'}</div>
                <div style={{marginBottom:8}}><b>Aliases:</b> {rec.aliases?.length?rec.aliases.join(', '):'None specified'}</div>
                <div style={{marginBottom:8}}><b>Attributes:</b> {rec.attributes_json?'See database':'Not specified in source'}</div>
                <div style={{marginBottom:8}}><b>Actions:</b> {rec.actions_json?'See database':'Not specified in source'}</div>
                <div style={{marginBottom:8}}><b>Emotions:</b> {rec.emotions_json?'See database':'Not specified in source'}</div>
                <div style={{marginBottom:8}}><b>Relationships:</b> {rec.relationships_json?'See database':'Not specified in source'}</div>
                <div style={{marginBottom:8}}><b>Source Evidence:</b> {rec.source_refs_json?JSON.parse(rec.source_refs_json)[0]?.evidence||'—':'—'}</div>
                <div style={{marginBottom:8}}><b>Classification:</b> {rec.classification||'EXPLICIT'}</div>
                <div style={{marginBottom:8}}><b>User Overrides:</b> {rec.user_overrides?Object.keys(JSON.parse(rec.user_overrides)||{}).length>0?'Present':'None':'None'}</div>
              </details>
            </div>
          </div>}
        </div>
      );
    }
    case 'LOCATION':{
      const rec=item;
      return (
        <div style={{padding:16,background:expanded?'#f8fafc':'#fff',borderRadius:12,border:'1px solid #e2e8f0',boxShadow:expanded?'0 4px 12px rgba(0,0,0,0.08)':'0 1px 3px rgba(0,0,0,0.05)',transition:'all 0.2s'}}>
          <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:12}}>
            <div style={{width:48,height:48,borderRadius:8,background:LinearGradient(['#10b981','059669']),display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'18px'}}>📍</div>
            <div>
              <div style={{fontWeight:600,fontSize:14}}>{rec.name||'Unnamed Location'}</div>
              <div style={{fontSize:11,color:#64748b}}>{rec.category||'unknown'} · {rec.approval_status}</div>
            </div>
          </div>
          <div style={{fontSize:12,color:#64748b,marginBottom:8}}>{subtitle}</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:8}}>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Approval:</div>
              <div>{statusBadge}</div>
            </div>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Confidence:</div>
              <div>{confidence.toFixed(2)}</div>
            </div>
          </div>
          {expanded&&<div style={{marginTop:12,paddingTop:12,borderTop:'1px solid #e2e8f0'}}>
            <details style={{fontSize:13,lineHeight:1.6}}>
              <summary style={{fontWeight:600,cursor:'pointer'}}>
                Expanded Details
              </summary>
              <div>
                <div style={{marginBottom:8}}><b>Location ID:</b> {rec.id||'—'}</div>
                <div style={{marginBottom:8}}><b>Name:</b> {rec.name||'—'}</div>
                <div style={{marginBottom:8}}><b>Type:</b> {rec.category||'—'}</div>
                <div style={{marginBottom:8}}><b>Description:</b> {rec.description||'—'}</div>
                <div style={{marginBottom:8}}><b>Parent Location:</b> {rec.parent_location||'—'}</div>
                <div style={{marginBottom:8}}><b>Child Locations:</b> {rec.child_locations||'—'}</div>
                <div style={{marginBottom:8}}><b>Geography:</b> {rec.geography||'—'}</div>
                <div style={{marginBottom:8}}><b>Architecture:</b> {rec.architecture||'—'}</div>
                <div style={{marginBottom:8}}><b>Interior/Exterior:</b> {rec.interior_exterior||'—'}</div>
                <div style={{marginBottom:8}}><b>Environment:</b> {rec.environment||'—'}</div>
                <div style={{marginBottom:8}}><b>Weather:</b> {rec.weather||'—'}</div>
                <div style={{marginBottom:8}}><b>Lighting:</b> {rec.lighting||'—'}</div>
                <div style={{marginBottom:8}}><b>Time of Day:</b> {rec.time_of_day||'—'}</div>
                <div style={{marginBottom:8}}><b>Atmosphere:</b> {rec.atmosphere||'—'}</div>
                <div style={{marginBottom:8}}><b>Important Visual Elements:</b> {rec.importants||'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Characters:</b> {rec.associated_characters||'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Objects:</b> {rec.associated_objects||'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Events:</b> {rec.associated_events||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Evidence:</b> {rec.source_refs_json?JSON.parse(rec.source_refs_json)[0]?.evidence||'—':'—'}</div>
                <div style={{marginBottom:8}}><b>Classification:</b> {rec.classification||'EXPLICIT'}</div>
                <div style={{marginBottom:8}}><b>User Overrides:</b> {rec.user_overrides?Object.keys(JSON.parse(rec.user_overrides)||{}).length>0?'Present':'None':'None'}</div>
              </details>
            </div>
          </div>}
        </div>
      );
    }
    case 'OBJECT':{
      const rec=item;
      return (
        <div style={{padding:16,background:expanded?'#f8fafc':'#fff',borderRadius:12,border:'1px solid #e2e8f0',boxShadow:expanded?'0 4px 12px rgba(0,0,0,0.08)':'0 1px 3px rgba(0,0,0,0.05)',transition:'all 0.2s'}}>
          <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:12}}>
            <div style={{width:48,height:48,borderRadius:8,background:LinearGradient(['#8b5cf6','7c3aed']),display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'18px'}}>📦</div>
            <div>
              <div style={{fontWeight:600,fontSize:14}}>{rec.name||'Unnamed Object'}</div>
              <div style={{fontSize:11,color:#64748b}}>{rec.category||'other'} · {rec.approval_status}</div>
            </div>
          </div>
          <div style={{fontSize:12,color:#64748b,marginBottom:8}}>{subtitle}</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:8}}>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Approval:</div>
              <div>{statusBadge}</div>
            </div>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Confidence:</div>
              <div>{confidence.toFixed(2)}</div>
            </div>
          </div>
          {expanded&&<div style={{marginTop:12,paddingTop:12,borderTop:'1px solid #e2e8f0'}}>
            <details style={{fontSize:13,lineHeight:1.6}}>
              <summary style={{fontWeight:600,cursor:'pointer'}}>
                Expanded Details
              </summary>
              <div>
                <div style={{marginBottom:8}}><b>Object ID:</b> {rec.id||'—'}</div>
                <div style={{marginBottom:8}}><b>Name:</b> {rec.name||'—'}</div>
                <div style={{marginBottom:8}}><b>Aliases:</b> {rec.aliases?.length?rec.aliases.join(', '):'None specified'}</div>
                <div style={{marginBottom:8}}><b>Category:</b> {rec.category||'other'}</div>
                <div style={{marginBottom:8}}><b>Description:</b> {rec.description||'—'}</div>
                <div style={{marginBottom:8}}><b>Physical Characteristics:</b> {rec.attributes_json?'See database':'Not specified in source'}</div>
                <div style={{marginBottom:8}}><b>Colour:</b> {rec.attributes_json?.color||'—'}</div>
                <div style={{marginBottom:8}}><b>Material:</b> {rec.attributes_json?.material||'—'}</div>
                <div style={{marginBottom:8}}><b>Shape:</b> {rec.attributes_json?.shape||'—'}</div>
                <div style={{marginBottom:8}}><b>Size:</b> {rec.attributes_json?.size||'—'}</div>
                <div style={{marginBottom:8}}><b>Condition:</b> {rec.attributes_json?.condition||'—'}</div>
                <div style={{marginBottom:8}}><b>Function:</b> {rec.importance||'—'}</div>
                <div style={{marginBottom:8}}><b>Ownership:</b> {rec.user_overrides?JSON.parse(rec.user_overrides).ownership||'—':'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Characters:</b> {rec.associated_characters||'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Locations:</b> {rec.associated_locations||'—'}</div>
                <div style={{marginBottom:8}}><b>Associated Events:</b> {rec.associated_events||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Evidence:</b> {rec.source_refs_json?JSON.parse(rec.source_refs_json)[0]?.evidence||'—':'—'}</div>
                <div style={{marginBottom:8}}><b>Classification:</b> {rec.classification||'EXPLICIT'}</div>
                <div style={{marginBottom:8}}><b>User Overrides:</b> {rec.user_overrides?Object.keys(JSON.parse(rec.user_overrides)||{}).length>0?'Present':'None':'None'}</div>
              </details>
            </div>
          </div>}
        </div>
      );
    }
    case 'EVENT':{
      const rec=item;
      return (
        <div style={{padding:16,background:expanded?'#f8fafc':'#fff',borderRadius:12,border:'1px solid #e2e8f0',boxShadow:expanded?'0 4px 12px rgba(0,0,0,0.08)':'0 1px 3px rgba(0,0,0,0.05)',transition:'all 0.2s'}}>
          <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:12}}>
            <div style={{width:48,height:48,borderRadius:8,background:LinearGradient(['#f97316','ef4444']),display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'18px'}}>⚡</div>
            <div>
              <div style={{fontWeight:600,fontSize:14}}>{rec.title||'Unnamed Event'}</div>
              <div style={{fontSize:11,color:#64748b}}{rec.importance||'unknown'} · {rec.approval_status}</div>
            </div>
          </div>
          <div style={{fontSize:12,color:#64748b,marginBottom:8}}>{subtitle}</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:8}}>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Approval:</div>
              <div>{statusBadge}</div>
            </div>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Confidence:</div>
              <div>{confidence.toFixed(2)}</div>
            </div>
          </div>
          {expanded&&<div style={{marginTop:12,paddingTop:12,borderTop:'1px solid #e2e8f0'}}>
            <details style={{fontSize:13,lineHeight:1.6}}>
              <summary style={{fontWeight:600,cursor:'pointer'}}>
                Expanded Details
              </summary>
              <div>
                <div style={{marginBottom:8}}><b>Event ID:</b> {rec.id||'—'}</div>
                <div style={{marginBottom:8}}><b>Title:</b> {rec.title||'—'}</div>
                <div style={{marginBottom:8}}><b>Description:</b> {rec.description||'—'}</div>
                <div style={{marginBottom:8}}><b>Event Type:</b> {rec.event_type||'ACTION'}</div>
                <div style={{marginBottom:8}}><b>Sequence Number:</b> {rec.sequence_number||'—'}</div>
                <div style={{marginBottom:8}}><b>Narrative Position:</b> {rec.narrative_position||'—'}</div>
                <div style={{marginBottom:8}}><b>Chronological Position:</b> {rec.chronological_position||'undetermined'}</div>
                <div style={{marginBottom:8}}><b>Main Action:</b> {rec.main_action||'—'}</div>
                <div style={{marginBottom:8}}><b>Trigger:</b> {rec.trigger||'—'}</div>
                <div style={{marginBottom:8}}><b>Cause:</b> {rec.cause||'—'}</div>
                <div style={{marginBottom:8}}><b>Consequence:</b> {rec.consequence||'—'}</div>
                <div style={{marginBottom:8}}><b>Characters Involved:</b> {rec.characters_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Location:</b> {rec.location_id||'—'}</div>
                <div style={{marginBottom:8}}><b>Objects Involved:</b> {rec.objects_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Emotions:</b> {rec.emotions_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Importance:</b> {rec.importance||'—'}</div>
                <div style={{marginBottom:8}}><b>Dependencies:</b> {rec.dependencies_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Source References:</b> {rec.source_refs_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Classification:</b> {rec.classification||'EXPLICIT'}</div>
                <div style={{marginBottom:8}}><b>User Overrides:</b> {rec.user_overrides?Object.keys(JSON.parse(rec.user_overrides)||{}).length>0?'Present':'None':'None'}</div>
              </details>
            </div>
          </div>}
        </div>
      );
    }
    case 'RELATIONSHIP':{
      const rec=item;
      return (
        <div style={{padding:16,background:expanded?'#f8fafc':'#fff',borderRadius:12,border:'1px solid #e2e8f0',boxShadow:expanded?'0 4px 12px rgba(0,0,0,0.08)':'0 1px 3px rgba(0,0,0,0.05)',transition:'all 0.2s'}}>
          <div style={{display:'flex',alignItems:'center',gap:12,marginBottom:12}}>
            <div style={{width:48,height:48,borderRadius:8,background:LinearGradient(['#ec4899','db2777']),display:'flex',alignItems:'center',justifyContent:'center',color:'white',fontWeight:'bold',fontSize:'18px'}}>🔗</div>
            <div>
              <div style={{fontWeight:600,fontSize:14}}>{name||'Relationship'}</div>
              <div style={{fontSize:11,color:#64748b}}{rec.relationship_type||'—'} · {rec.approval_status}</div>
            </div>
          </div>
          <div style={{fontSize:12,color:#64748b,marginBottom:8}}>{subtitle}</div>
          <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:12,marginBottom:8}}>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Approval:</div>
              <div>{statusBadge}</div>
            </div>
            <div>
              <div style={{fontSize:11,color:#64748b}}>Confidence:</div>
              <div>{confidence.toFixed(2)}</div>
            </div>
          </div>
          {expanded&&<div style={{marginTop:12,paddingTop:12,borderTop:'1px solid #e2e8f0'}}>
            <details style={{fontSize:13,lineHeight:1.6}}>
              <summary style={{fontWeight:600,cursor:'pointer'}}>
                Expanded Details
              </summary>
              <div>
                <div style={{marginBottom:8}}><b>Relationship ID:</b> {rec.id||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Entity Type:</b> {rec.source_entity_type||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Entity ID:</b> {rec.source_entity_id||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Entity Name:</b> {rec.source_name||'—'}</div>
                <div style={{marginBottom:8}}><b>Relationship Type:</b> {rec.relationship_type||'—'}</div>
                <div style={{marginBottom:8}}><b>Target Entity Type:</b> {rec.target_entity_type||'—'}</div>
                <div style={{marginBottom:8}}><b>Target Entity ID:</b> {rec.target_entity_id||'—'}</div>
                <div style={{marginBottom:8}}><b>Target Entity Name:</b> {rec.target_name||'—'}</div>
                <div style={{marginBottom:8}}><b>Direction:</b> {rec.direction||'forward'}</div>
                <div style={{marginBottom:8}}><b>Description:</b> {rec.description||'—'}</div>
                <div style={{marginBottom:8}}><b>Evidence:</b> {rec.evidence||'—'}</div>
                <div style={{marginBottom:8}}><b>Source Reference:</b> {rec.source_refs_json?'See database':'—'}</div>
                <div style={{marginBottom:8}}><b>Classification:</b> {rec.classification||'EXPLICIT'}</div>
                <div style={{marginBottom:8}}><b>User Overrides:</b> {rec.user_overrides?Object.keys(JSON.parse(rec.user_overrides)||{}).length>0?'Present':'None':'None'}</div>
              </details>
            </div>
          </div>}
        </div>
      );
    }
    default:return<div>Unknown category: {category}</div>;
  }}
  // Card action buttons
  const actions=()=>{
    const pending=item.approval_status!=='APPROVED'&&item.approval_status!=='REJECTED';
    return (
      <div style={{display:'flex',gap:8,marginTop:12,justifyContent:'flex-end'}}>
        {pending&&<button className="secondary" style={{padding:'6px 12px',fontSize:'12px'}} onClick={()=>onApprove()}>Approve</button>}
        {pending&&<button className="secondary" style={{padding:'6px 12px',fontSize:'12px',background:'#f3f4f6'}} onClick={()=>onReject()}>Reject</button>}
        {onEdit&&<button className="secondary" style={{padding:'6px 12px',fontSize:'12px'}} onClick={()=>onEdit()}>Edit</button>}
      </div>
    )
  }
  return <div style={{transition:'all 0.2s'}}{cardBody()}{actions()}</div>;
}