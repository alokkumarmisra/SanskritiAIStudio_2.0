import { useEffect, useMemo, useState } from 'react'
import { NavLink, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Boxes, CheckCircle2, Clock3, Image as ImageIcon, Layers3, LoaderCircle, Palette, Play, RefreshCw, ShieldCheck, Sparkles, Trash2, XCircle } from 'lucide-react'

const api = async (path: string, options?: RequestInit) => {
  const r = await fetch('/api/v1' + path, { ...options, headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) } })
  const t = await r.text(); let d: any = null; try { d = t ? JSON.parse(t) : null } catch { d = t }
  if (!r.ok) throw new Error((d && (d.detail?.message || (typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail)) || d.message)) || r.statusText)
  return d
}
const qstr = (v: any) => Array.isArray(v) ? v.join(', ') : (v ?? '')
const arr = (v: string) => v.split(',').map(s => s.trim()).filter(Boolean)

const tabs = ['Overview','Character Assets','Location Assets','Object Assets','Visual Style Bible','Generation Queue','Asset Review','Asset Library','Settings'] as const
type Tab = typeof tabs[number]

function Badge({status}:{status:string}){ return <span className={'badge status-'+String(status||'draft').toLowerCase().replace(/[^a-z0-9]+/g,'-')}>{status||'DRAFT'}</span> }
function Img({src, alt, style}:{src:string;alt:string;style?:any}){ return <img src={src} alt={alt} style={{width:'100%',height:'100%',objectFit:'cover',display:'block',...style}} onError={(e:any)=>{e.currentTarget.style.display='none'}}/> }

export function AssetStudio(){
  const { id='' } = useParams()
  const qc = useQueryClient()
  const [tab,setTab] = useState<Tab>('Overview')
  const [msg,setMsg] = useState('')
  const [busy,setBusy] = useState('')
  const [selectedImageId,setSelectedImageId] = useState('')
  const [filter,setFilter] = useState('')

  const overview = useQuery<any>({queryKey:['asset-overview',id], queryFn:()=>api(`/projects/${id}/asset-studio/overview`), refetchInterval: 4000})
  const specs = useQuery<any[]>({queryKey:['asset-specs',id], queryFn:()=>api(`/projects/${id}/asset-specs`), refetchInterval: 8000})
  const images = useQuery<any[]>({queryKey:['asset-images',id], queryFn:()=>api(`/projects/${id}/asset-images`), refetchInterval: 4000})
  const jobs = useQuery<any[]>({queryKey:['asset-jobs',id], queryFn:()=>api(`/projects/${id}/asset-generation-jobs`), refetchInterval: 3000})
  const style = useQuery<any>({queryKey:['style-bible',id], queryFn:()=>api(`/projects/${id}/style-bible`)})
  const comfy = useQuery<any>({queryKey:['comfy-discover'], queryFn:()=>api('/providers/comfyui/discover'), retry:false})
  const workflows = useQuery<any>({queryKey:['comfy-workflows'], queryFn:()=>api('/providers/comfyui/workflows'), retry:false})

  const allSpecs = specs.data || []
  const allImages = images.data || []
  const allJobs = jobs.data || []
  const charSpecs = allSpecs.filter(s=>s.canonical_entity_type==='CHARACTER')
  const locSpecs = allSpecs.filter(s=>s.canonical_entity_type==='LOCATION')
  const objSpecs = allSpecs.filter(s=>s.canonical_entity_type==='OBJECT')
  const selectedImage = allImages.find((i:any)=>i.id===selectedImageId) || null

  async function run(label:string, fn:()=>Promise<any>){
    setBusy(label); setMsg('')
    try{ await fn(); await Promise.all([qc.invalidateQueries({queryKey:['asset-overview',id]}), qc.invalidateQueries({queryKey:['asset-specs',id]}), qc.invalidateQueries({queryKey:['asset-images',id]}), qc.invalidateQueries({queryKey:['asset-jobs',id]}), qc.invalidateQueries({queryKey:['style-bible',id]})]); setMsg(label+' completed.') }
    catch(e:any){ setMsg(e.message || String(e)) }
    finally{ setBusy('') }
  }

  const syncSpecs = () => run('Requirement sync', ()=>api(`/projects/${id}/asset-specs/sync`, {method:'POST'}))
  const generateSpec = (specId:string, asset_type='master') => run('Generation queued', ()=>api(`/asset-specs/${specId}/generate`, {method:'POST', body: JSON.stringify({asset_type})}))
  const approveImage = (imageId:string, status='APPROVED', set_as_master=false) => run('Image review', ()=>api(`/asset-images/${imageId}/approve`, {method:'POST', body: JSON.stringify({status, set_as_master})}))
  const setMaster = (imageId:string) => run('Set master', ()=>api(`/asset-images/${imageId}/approve`, {method:'POST', body: JSON.stringify({status:'APPROVED', set_as_master:true})}))
  const archiveImage = (imageId:string) => run('Archive', ()=>api(`/asset-images/${imageId}/archive`, {method:'POST'}))
  const retryJob = (jobId:string) => run('Retry', ()=>api(`/asset-generation-jobs/${jobId}/retry`, {method:'POST'}))
  const cancelJob = (jobId:string) => run('Cancel', ()=>api(`/asset-generation-jobs/${jobId}/cancel`, {method:'POST'}))

  return <div className="production-director">
    <div className="title-row">
      <div><span className="eyebrow">PHASE 4</span><h1>Asset Studio</h1><p>Generate, review, approve, and manage reusable production assets. Local ComfyUI generation only.</p></div>
      <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
        <button className="primary" disabled={!!busy} onClick={syncSpecs}><RefreshCw size={15}/> {busy==='Requirement sync'?'Syncing…':'Sync Requirements'}</button>
        <NavLink className="secondary" to={`/projects/${id}/production`}><Layers3 size={15}/> Production Blueprint</NavLink>
      </div>
    </div>
    {msg && <div className="panel" style={{marginBottom:12}}>{msg}</div>}
    <div className="panel" style={{marginBottom:12}}>
      <div className="resource-line">
        <span>Specs <b>{overview.data?.total_specs ?? '…'}</b></span>
        <span>Images <b>{overview.data?.total_images ?? '…'}</b></span>
        <span>Approved <b>{overview.data?.approved_images ?? '…'}</b></span>
        <span>Missing masters <b>{overview.data?.missing_master_count ?? '…'}</b></span>
        <span>Active jobs <b>{overview.data?.active_jobs ?? '…'}</b></span>
        <span>ComfyUI <b>{comfy.data?.available ? 'Available' : (comfy.isLoading ? 'Checking…' : 'Unavailable')}</b></span>
      </div>
    </div>

    <div style={{display:'flex',gap:8,flexWrap:'wrap',marginBottom:12}}>
      {tabs.map(t=><button key={t} className={tab===t?'primary':'secondary'} onClick={()=>setTab(t)}>{t}</button>)}
    </div>

    {tab==='Overview' && <OverviewTab overview={overview.data} onSync={syncSpecs} busy={!!busy} />}
    {tab==='Character Assets' && <EntityAssetsTab kind="CHARACTER" specs={charSpecs} images={allImages} jobs={allJobs} onGenerate={generateSpec} onApprove={approveImage} onSetMaster={setMaster} onSelectImage={setSelectedImageId} selectedImage={selectedImage} />}
    {tab==='Location Assets' && <EntityAssetsTab kind="LOCATION" specs={locSpecs} images={allImages} jobs={allJobs} onGenerate={generateSpec} onApprove={approveImage} onSetMaster={setMaster} onSelectImage={setSelectedImageId} selectedImage={selectedImage} />}
    {tab==='Object Assets' && <EntityAssetsTab kind="OBJECT" specs={objSpecs} images={allImages} jobs={allJobs} onGenerate={generateSpec} onApprove={approveImage} onSetMaster={setMaster} onSelectImage={setSelectedImageId} selectedImage={selectedImage} />}
    {tab==='Visual Style Bible' && <StyleBibleTab projectId={id} style={style.data} comfy={comfy.data} workflows={workflows.data} onSaved={()=>{qc.invalidateQueries({queryKey:['style-bible',id]}); qc.invalidateQueries({queryKey:['asset-overview',id]})}} />}
    {tab==='Generation Queue' && <QueueTab jobs={allJobs} onRetry={retryJob} onCancel={cancelJob} />}
    {tab==='Asset Review' && <ReviewTab images={allImages} onApprove={approveImage} onSetMaster={setMaster} onArchive={archiveImage} onSelect={setSelectedImageId} selected={selectedImage} filter={filter} setFilter={setFilter} />}
    {tab==='Asset Library' && <LibraryTab images={allImages} onSelect={setSelectedImageId} selected={selectedImage} onArchive={archiveImage} />}
    {tab==='Settings' && <SettingsTab comfy={comfy.data} workflows={workflows.data} onRefresh={()=>{qc.invalidateQueries({queryKey:['comfy-discover']}); qc.invalidateQueries({queryKey:['comfy-workflows']})}} />}
  </div>
}

function OverviewTab({overview,onSync,busy}:{overview:any;onSync:()=>void;busy:boolean}){
  if(!overview) return <div className="loading"><LoaderCircle className="spin" size={18}/> Loading asset overview…</div>
  const cats = Object.entries(overview.by_category||{})
  return <div>
    <div className="stats">
      <div className="stat"><div className="stat-top"><span>REQUIRED SPECS</span><Boxes/></div><strong>{overview.total_specs}</strong></div>
      <div className="stat"><div className="stat-top"><span>GENERATED IMAGES</span><ImageIcon/></div><strong>{overview.total_images}</strong></div>
      <div className="stat"><div className="stat-top"><span>APPROVED</span><CheckCircle2/></div><strong>{overview.approved_images}</strong></div>
      <div className="stat"><div className="stat-top"><span>ACTIVE JOBS</span><Clock3/></div><strong>{overview.active_jobs}</strong></div>
    </div>
    <div className="grid2">
      <section className="panel">
        <div className="panel-head"><div><h2>Asset categories</h2><p className="muted">Specs and master references by entity type.</p></div></div>
        {cats.length?cats.map(([k,v]:any)=><div className="project-row" key={k}><div className="project-name"><b>{k}</b><span>{v.specs} specs � {v.master_images} masters</span></div><Badge status={v.master_images>=v.specs && v.specs>0 ? 'APPROVED':'NEEDS_REVIEW'}/></div>):<div className="empty">No asset specs yet. Run “Sync Requirements”.</div>}
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Missing master references</h2><p className="muted">These specs do not have an approved master image yet.</p></div></div>
        {overview.missing_master_specs?.length?overview.missing_master_specs.map((m:any)=><div className="project-row" key={m.id}><div className="project-name"><b>{m.name}</b><span>{m.entity_type}</span></div><Badge status="MISSING"/></div>):<div className="empty">All specs have a master image set, or no specs exist yet.</div>}
      </section>
    </div>
  </div>
}

function SpecCard({spec, images, jobs, onGenerate, onApprove, onSetMaster, onSelectImage}:{spec:any;images:any[];jobs:any[];onGenerate:(id:string,type:string)=>void;onApprove:(id:string,status:string,master?:boolean)=>void;onSetMaster:(id:string)=>void;onSelectImage:(id:string)=>void}){
  const specImages = images.filter(i=>i.spec_id===spec.id && i.reuse_status!=='ARCHIVED')
  const master = specImages.find(i=>i.is_master) || specImages.find(i=>i.id===spec.master_image_id)
  const activeJob = jobs.find(j=>j.spec_id===spec.id && ['PENDING','QUEUED','INITIALIZING','RUNNING'].includes(j.status))
  const [assetType,setAssetType] = useState('master')
  return <div className="panel" style={{marginBottom:12}}>
    <div className="panel-head">
      <div><h2>{spec.name}</h2><p className="muted">{spec.canonical_entity_type} � v{spec.version} � {specImages.length} image(s)</p></div>
      <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}><Badge status={spec.approval_status}/>{spec.master_image_id && <span className="pill good">Master set</span>}</div>
    </div>
    <div style={{display:'grid',gridTemplateColumns:'180px 1fr',gap:16}}>
      <div style={{background:'#1112',border:'1px solid var(--line,#333)',borderRadius:8,aspectRatio:'1/1',overflow:'hidden',display:'flex',alignItems:'center',justifyContent:'center'}}>
        {master ? <Img src={`/api/v1/asset-images/${master.id}/thumbnail`} alt={master.name}/> : <div className="muted" style={{padding:12,textAlign:'center'}}><ImageIcon size={28}/><div style={{marginTop:8}}>No master reference</div></div>}
      </div>
      <div>
        <p className="muted" style={{whiteSpace:'pre-wrap'}}>{spec.description || spec.reference_prompt || 'No description.'}</p>
        <div style={{display:'flex',gap:8,flexWrap:'wrap',marginTop:10,alignItems:'center'}}>
          <select value={assetType} onChange={e=>setAssetType(e.target.value)}>
            {['master','front','side','back','closeup','three_quarter','expression_sheet','pose_sheet','clothing','accessory','variation'].map(x=><option key={x} value={x}>{x}</option>)}
          </select>
          <button className="primary" disabled={!!activeJob} onClick={()=>onGenerate(spec.id, assetType)}><Play size={14}/> {activeJob? 'Job active…':'Generate'}</button>
        </div>
        {activeJob && <div className="muted" style={{marginTop:8}}>Job {activeJob.status}: {activeJob.progress_message || 'Processing'} </div>}
        <details style={{marginTop:10}}>
          <summary className="muted">Prompt / spec details</summary>
          <div style={{marginTop:8}}><b>Reference prompt</b><pre style={{whiteSpace:'pre-wrap'}}>{spec.reference_prompt || '(empty)'}</pre></div>
          {spec.negative_prompt && <div><b>Negative prompt</b><pre style={{whiteSpace:'pre-wrap'}}>{spec.negative_prompt}</pre></div>}
          <div><b>Spec</b><pre style={{whiteSpace:'pre-wrap',maxHeight:220,overflow:'auto'}}>{JSON.stringify(spec.spec,null,2)}</pre></div>
        </details>
      </div>
    </div>
    {specImages.length>0 && <div style={{marginTop:12}}>
      <div className="muted" style={{marginBottom:8}}>Generated images</div>
      <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(140px,1fr))',gap:10}}>
        {specImages.map(img=><button key={img.id} className="panel" style={{padding:0,overflow:'hidden',textAlign:'left',cursor:'pointer',border: img.is_master?'2px solid var(--green,#4caf50)':'1px solid var(--line,#333)'}} onClick={()=>onSelectImage(img.id)}>
          <div style={{aspectRatio:'1/1',background:'#1112',overflow:'hidden'}}><Img src={`/api/v1/asset-images/${img.id}/thumbnail`} alt={img.name}/></div>
          <div style={{padding:8}}>
            <div style={{fontSize:12,fontWeight:600}}>{img.asset_type}</div>
            <div style={{display:'flex',gap:6,alignItems:'center',marginTop:4}}><Badge status={img.approval_status}/>{img.is_master && <span className="pill good">MASTER</span>}</div>
          </div>
        </button>)}
      </div>
    </div>}
  </div>
}

function EntityAssetsTab({kind,specs,images,jobs,onGenerate,onApprove,onSetMaster,onSelectImage,selectedImage}:{kind:string;specs:any[];images:any[];jobs:any[];onGenerate:(id:string,type:string)=>void;onApprove:(id:string,status:string,master?:boolean)=>void;onSetMaster:(id:string)=>void;onSelectImage:(id:string)=>void;selectedImage:any}){
  return <div>
    {specs.length===0 && <div className="panel"><div className="empty">No {kind.toLowerCase()} specs found. Sync requirements from the approved blueprints first.</div></div>}
    {specs.map(spec=><SpecCard key={spec.id} spec={spec} images={images} jobs={jobs} onGenerate={onGenerate} onApprove={onApprove} onSetMaster={onSetMaster} onSelectImage={onSelectImage}/>)}
    {selectedImage && <ImageDetail image={selectedImage} onApprove={onApprove} onSetMaster={onSetMaster} />}
  </div>
}

function ImageDetail({image,onApprove,onSetMaster}:{image:any;onApprove:(id:string,status:string,master?:boolean)=>void;onSetMaster:(id:string)=>void}){
  if(!image) return null
  return <section className="panel" style={{marginTop:12}}>
    <div className="panel-head"><div><h2>Asset detail: {image.name}</h2><p className="muted">{image.asset_category} / {image.asset_type} � v{image.version}</p></div><div style={{display:'flex',gap:8,flexWrap:'wrap'}}><Badge status={image.approval_status}/>{image.is_master && <span className="pill good">MASTER</span>}</div></div>
    <div style={{display:'grid',gridTemplateColumns:'minmax(260px,420px) 1fr',gap:16}}>
      <div style={{background:'#1112',border:'1px solid var(--line,#333)',borderRadius:8,overflow:'hidden'}}><Img src={`/api/v1/asset-images/${image.id}/file`} alt={image.name} style={{objectFit:'contain',maxHeight:420}}/></div>
      <div>
        <div className="review">
          <span>Asset ID</span><b>{image.id}</b>
          <span>Entity</span><b>{image.canonical_entity_type} / {image.canonical_entity_id || '-'}</b>
          <span>File</span><b>{image.file_path}</b>
          <span>Format / Size</span><b>{image.file_format || '?'} � {image.width||'?'}x{image.height||'?'} � {image.file_size_bytes ? `${(image.file_size_bytes/1024).toFixed(1)} KB` : '?'}</b>
          <span>Model / Workflow</span><b>{image.model || '-'} / {image.workflow || '-'}</b>
          <span>Seed</span><b>{image.seed ?? '-'}</b>
          <span>SHA256</span><b style={{wordBreak:'break-all'}}>{image.sha256 || '-'}</b>
        </div>
        <div style={{display:'flex',gap:8,flexWrap:'wrap',marginTop:12}}>
          <button className="primary" onClick={()=>onApprove(image.id,'APPROVED',false)}><CheckCircle2 size={14}/> Approve</button>
          <button className="secondary" onClick={()=>onSetMaster(image.id)}><ShieldCheck size={14}/> Approve as Master</button>
          <button className="secondary" onClick={()=>onApprove(image.id,'REJECTED',false)}><XCircle size={14}/> Reject</button>
        </div>
        <details style={{marginTop:12}}><summary className="muted">Prompt / settings</summary>
          <pre style={{whiteSpace:'pre-wrap'}}>{image.prompt_text || ''}</pre>
          {image.negative_prompt_text && <><b>Negative</b><pre style={{whiteSpace:'pre-wrap'}}>{image.negative_prompt_text}</pre></>}
          <b>Settings</b><pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(image.generation_settings||{},null,2)}</pre>
        </details>
        <details style={{marginTop:12}}><summary className="muted">Quality checks</summary>
          {(image.quality_checks||[]).length ? (image.quality_checks||[]).map((c:any,i:number)=><div key={i} style={{display:'flex',gap:8,marginTop:6}}><Badge status={c.status}/><span><b>{c.check_name}</b> � {c.message}</span></div>) : <div className="muted">No checks recorded.</div>}
        </details>
      </div>
    </div>
  </section>
}

function StyleBibleTab({projectId,style,comfy,workflows,onSaved}:{projectId:string;style:any;comfy:any;workflows:any;onSaved:()=>void}){
  const [f,setF] = useState<any>(null)
  const [msg,setMsg] = useState('')
  useEffect(()=>{ setF({
    name: style?.name || 'Project Visual Style Bible',
    art_direction: style?.art_direction || '',
    visual_genre: style?.visual_genre || '',
    rendering_style: style?.rendering_style || '',
    realism_level: style?.realism_level || '',
    color_palette: qstr(style?.color_palette || []),
    lighting_philosophy: style?.lighting_philosophy || '',
    contrast: style?.contrast || '',
    materials: style?.materials || '',
    texture: style?.texture || '',
    environmental_mood: style?.environmental_mood || '',
    camera_aesthetic: style?.camera_aesthetic || '',
    composition_preferences: style?.composition_preferences || '',
  }) }, [style?.id, style?.version])
  if(!f) return <div className="loading"><LoaderCircle className="spin" size={18}/> Loading style bible…</div>
  const set=(k:string,v:any)=>setF({...f,[k]:v})
  async function save(){
    setMsg('')
    try{
      await api(`/projects/${projectId}/style-bible`, {method:'PUT', body: JSON.stringify({...f, color_palette: arr(f.color_palette), image_quality_targets:{}, reference_image_ids:[]})})
      setMsg('Style Bible saved.'); onSaved()
    }catch(e:any){ setMsg(e.message||String(e)) }
  }
  async function approve(){
    setMsg('')
    try{ await api(`/projects/${projectId}/style-bible/approve`, {method:'POST'}); setMsg('Style Bible approved.'); onSaved() }catch(e:any){ setMsg(e.message||String(e)) }
  }
  return <section className="panel">
    <div className="panel-head"><div><h2>Visual Style Bible</h2><p className="muted">Project-wide visual direction used by all asset generation.</p></div><div style={{display:'flex',gap:8,alignItems:'center'}}>{style?.approval_status && <Badge status={style.approval_status}/>}<button className="secondary" onClick={approve}><ShieldCheck size={14}/> Approve</button></div></div>
    {msg && <div className="notice" style={{marginBottom:10}}>{msg}</div>}
    <div className="form-grid">
      <label>Style Bible name<input value={f.name} onChange={e=>set('name',e.target.value)}/></label>
      <label>Visual genre<input value={f.visual_genre} onChange={e=>set('visual_genre',e.target.value)} placeholder="e.g. mythological realism"/></label>
      <label>Rendering style<input value={f.rendering_style} onChange={e=>set('rendering_style',e.target.value)} placeholder="e.g. cinematic painterly"/></label>
      <label>Realism level<input value={f.realism_level} onChange={e=>set('realism_level',e.target.value)} placeholder="e.g. semi-realistic"/></label>
      <label>Color palette (comma-separated)<input value={f.color_palette} onChange={e=>set('color_palette',e.target.value)} placeholder="saffron, deep blue, gold"/></label>
      <label>Contrast<input value={f.contrast} onChange={e=>set('contrast',e.target.value)}/></label>
      <label>Lighting philosophy<input value={f.lighting_philosophy} onChange={e=>set('lighting_philosophy',e.target.value)}/></label>
      <label>Materials<input value={f.materials} onChange={e=>set('materials',e.target.value)}/></label>
      <label>Texture<input value={f.texture} onChange={e=>set('texture',e.target.value)}/></label>
      <label>Environmental mood<input value={f.environmental_mood} onChange={e=>set('environmental_mood',e.target.value)}/></label>
      <label>Camera aesthetic<input value={f.camera_aesthetic} onChange={e=>set('camera_aesthetic',e.target.value)}/></label>
      <label>Composition preferences<input value={f.composition_preferences} onChange={e=>set('composition_preferences',e.target.value)}/></label>
    </div>
    <label style={{marginTop:10}}>Art direction<textarea value={f.art_direction} onChange={e=>set('art_direction',e.target.value)} rows={4}/></label>
    <div style={{display:'flex',gap:8,marginTop:12}}><button className="primary" onClick={save}><Sparkles size={14}/> Save Style Bible</button></div>
  </section>
}

function QueueTab({jobs,onRetry,onCancel}:{jobs:any[];onRetry:(id:string)=>void;onCancel:(id:string)=>void}){
  return <section className="panel">
    <div className="panel-head"><div><h2>Generation Queue</h2><p className="muted">Persistent asset generation jobs. GPU concurrency is limited to one active job.</p></div><span className="badge">{jobs.length} JOBS</span></div>
    {jobs.length?jobs.map(j=><div className="job-row" key={j.id} style={{alignItems:'flex-start'}}>
      <div style={{flex:1}}>
        <b>{j.asset_category} / {j.asset_type}</b>
        <span style={{display:'block'}} className="muted">{j.id}</span>
        <span style={{display:'block'}} className="muted">{j.prompt ? j.prompt.slice(0,140) : '(no prompt)'}{j.prompt && j.prompt.length>140?'…':''}</span>
        <span style={{display:'block'}} className="muted">Model: {j.model||'-'} � Workflow: {j.workflow||'-'} � Seed: {j.seed ?? '-'}</span>
        {j.progress_message && <span style={{display:'block'}} className="muted">Status: {j.progress_message}</span>}
        {j.error_message && <span style={{display:'block',color:'var(--red,#d66)'}}>Error: {j.error_message}</span>}
      </div>
      <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
        <Badge status={j.status}/>
        {['PENDING','QUEUED','INITIALIZING','RUNNING'].includes(j.status) && <button className="text-link" onClick={()=>onCancel(j.id)}>Cancel</button>}
        {['FAILED','CANCELLED'].includes(j.status) && <button className="text-link" onClick={()=>onRetry(j.id)}>Retry</button>}
      </div>
    </div>):<div className="empty">No generation jobs yet. Generate an asset from a spec.</div>}
  </section>
}

function ReviewTab({images,onApprove,onSetMaster,onArchive,onSelect,selected,filter,setFilter}:{images:any[];onApprove:(id:string,status:string,master?:boolean)=>void;onSetMaster:(id:string)=>void;onArchive:(id:string)=>void;onSelect:(id:string)=>void;selected:any;filter:string;setFilter:(v:string)=>void}){
  const items = images.filter(i=>i.reuse_status!=='ARCHIVED').filter(i=>!filter || `${i.name} ${i.asset_category} ${i.asset_type} ${i.approval_status}`.toLowerCase().includes(filter.toLowerCase()))
  return <div>
    <section className="panel">
      <div className="panel-head"><div><h2>Asset Review Dashboard</h2><p className="muted">Review generated assets before they become production references.</p></div><span className="badge">{items.length} ASSETS</span></div>
      <div style={{marginBottom:12}}><input value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Filter by name, category, type, status"/></div>
      {items.length? <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill,minmax(220px,1fr))',gap:12}}>
        {items.map(img=><div key={img.id} className="panel" style={{padding:0,overflow:'hidden'}}>
          <button style={{all:'unset',cursor:'pointer',display:'block'}} onClick={()=>onSelect(img.id)}>
            <div style={{aspectRatio:'4/3',background:'#1112',overflow:'hidden'}}><Img src={`/api/v1/asset-images/${img.id}/thumbnail`} alt={img.name}/></div>
          </button>
          <div style={{padding:10}}>
            <div style={{fontWeight:600}}>{img.name}</div>
            <div className="muted" style={{fontSize:12}}>{img.asset_category} / {img.asset_type} � v{img.version}</div>
            <div style={{display:'flex',gap:6,marginTop:6,flexWrap:'wrap'}}><Badge status={img.approval_status}/>{img.is_master && <span className="pill good">MASTER</span>}</div>
            <div style={{display:'flex',gap:6,marginTop:8,flexWrap:'wrap'}}>
              <button className="text-link" onClick={()=>onApprove(img.id,'APPROVED',false)}>Approve</button>
              <button className="text-link" onClick={()=>onApprove(img.id,'REJECTED',false)}>Reject</button>
              <button className="text-link" onClick={()=>onSetMaster(img.id)}>Set master</button>
            </div>
          </div>
        </div>)}
      </div> : <div className="empty">No generated assets to review yet.</div>}
    </section>
    {selected && <ImageDetail image={selected} onApprove={onApprove} onSetMaster={onSetMaster} />}
  </div>
}

function LibraryTab({images,onSelect,selected,onArchive}:{images:any[];onSelect:(id:string)=>void;selected:any;onArchive:(id:string)=>void}){
  const [showArchived,setShowArchived] = useState(false)
  const items = images.filter(i=> showArchived ? i.reuse_status==='ARCHIVED' : i.reuse_status!=='ARCHIVED')
  return <div>
    <section className="panel">
      <div className="panel-head"><div><h2>Asset Library</h2><p className="muted">All generated asset files. Originals are never overwritten.</p></div><label style={{display:'flex',gap:8,alignItems:'center'}}><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Show archived</label></div>
      {items.length?items.map(img=><div className="project-row" key={img.id}>
        <div style={{width:56,height:56,background:'#1112',borderRadius:6,overflow:'hidden',flex:'0 0 auto'}}><Img src={`/api/v1/asset-images/${img.id}/thumbnail`} alt={img.name}/></div>
        <div className="project-name" style={{flex:1}}><b>{img.name}</b><span>{img.asset_category} / {img.asset_type} � {img.file_format} � {img.width||'?'}x{img.height||'?'} � v{img.version}</span></div>
        <Badge status={img.approval_status}/>
        {img.is_master && <span className="pill good">MASTER</span>}
        <button className="text-link" onClick={()=>onSelect(img.id)}>Open</button>
        {!showArchived && !img.is_master && <button className="text-link" onClick={()=>onArchive(img.id)}>Archive</button>}
      </div>):<div className="empty">No assets in this view.</div>}
    </section>
    {selected && <ImageDetail image={selected} onApprove={(id,status)=>{}} onSetMaster={()=>{}} />}
  </div>
}

function SettingsTab({comfy,workflows,onRefresh}:{comfy:any;workflows:any;onRefresh:()=>void}){
  return <div className="grid2">
    <section className="panel">
      <div className="panel-head"><div><h2>ComfyUI Integration</h2><p className="muted">Local ComfyUI provider discovery. No cloud APIs.</p></div><button className="secondary" onClick={onRefresh}><RefreshCw size={14}/> Refresh</button></div>
      <div className="review">
        <span>Base URL</span><b>{comfy?.base_url || 'http://localhost:8188'}</b>
        <span>Available</span><b>{comfy?.available ? 'Yes' : 'No'}</b>
        <span>Capabilities</span><b>{(comfy?.capabilities||[]).join(', ') || '-'}</b>
        <span>Error</span><b>{comfy?.health_error || comfy?.error || '-'}</b>
      </div>
      {comfy?.models && <details style={{marginTop:10}}><summary className="muted">Discovered models/nodes</summary><pre style={{whiteSpace:'pre-wrap',maxHeight:260,overflow:'auto'}}>{JSON.stringify(comfy.models,null,2)}</pre></details>}
    </section>
    <section className="panel">
      <div className="panel-head"><div><h2>Workflows</h2><p className="muted">Place ComfyUI API prompt JSON files in the workflows folder.</p></div></div>
      <p className="muted">Folder: <code>{workflows?.workflows_dir || '…'}</code></p>
      {workflows?.workflows?.length ? workflows.workflows.map((w:any)=><div className="project-row" key={w.filename}><div className="project-name"><b>{w.name}</b><span>{w.filename} � {w.format} � {w.node_count ?? '?'} nodes</span></div><Badge status={w.format==='comfyui_api_prompt'?'COMPATIBLE':'CHECK'}/></div>) : <div className="empty">No workflow JSON files found. Export a workflow in ComfyUI API format and place it in the workflows folder.</div>}
    </section>
  </div>
}
