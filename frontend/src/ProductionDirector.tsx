import { useEffect, useMemo, useState } from 'react'
import { NavLink, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ChevronDown, ChevronRight, Clapperboard, Film, LoaderCircle, Play, Plus, RefreshCw, Save, ShieldCheck, Trash2 } from 'lucide-react'

const api = async (path: string, options?: RequestInit) => {
  const r = await fetch('/api/v1' + path, { ...options, headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) } })
  const t = await r.text(); let d: any = null; try { d = t ? JSON.parse(t) : null } catch { d = t }
  if (!r.ok) throw new Error((d && (d.detail?.message || d.detail || d.message)) || r.statusText)
  return d
}
const qstr = (v: any) => Array.isArray(v) ? v.join(', ') : (v ?? '')
const arr = (v: string) => v.split(',').map(s => s.trim()).filter(Boolean)

function Badge({status}:{status:string}){ return <span className={'badge status-'+String(status||'draft').toLowerCase().replace(/[^a-z0-9]+/g,'-')}>{status||'DRAFT'}</span> }
function Field({label, value, onChange, area=false}:{label:string; value:any; onChange:(v:string)=>void; area?:boolean}){
  return <label>{label}{area ? <textarea value={value ?? ''} onChange={e=>onChange(e.target.value)} rows={3}/> : <input value={value ?? ''} onChange={e=>onChange(e.target.value)}/>}</label>
}

const tabs = ['Production Strategy','Narrative Structure','Scene Breakdown','Shot Breakdown','Camera Direction','Character Performance','Continuity','Asset Requirements','Production Review'] as const
type Tab = typeof tabs[number]

export function ProductionDirector(){
  const { id='' } = useParams()
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('Production Strategy')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState('')
  const [selScene, setSelScene] = useState<string>('')
  const [selShot, setSelShot] = useState<string>('')
  const q = useQuery<any>({queryKey:['production',id], queryFn:()=>api(`/projects/${id}/production`), refetchInterval: 5000})
  const data = q.data
  const c = data?.components || {}
  const strategy = c.strategy
  const sequences = c.sequences || []
  const scenes = c.scenes || []
  const shots = c.shots || []
  const perfs = c.performances || []
  const cines = c.cinematography || []
  const continuity = c.continuity || []
  const assets = c.asset_requirements || []
  const selectedScene = scenes.find((s:any)=>s.id===selScene) || scenes[0]
  const sceneShots = shots.filter((s:any)=>s.scene_id===(selectedScene?.id))
  const selectedShot = shots.find((s:any)=>s.id===selShot) || sceneShots[0]
  useEffect(()=>{ if(!selScene && scenes[0]) setSelScene(scenes[0].id) }, [scenes, selScene])
  useEffect(()=>{ if(selectedScene && !sceneShots.find((s:any)=>s.id===selShot)) setSelShot(sceneShots[0]?.id||'') }, [selectedScene?.id, shots.length])

  async function run(action:string, fn:()=>Promise<any>){ setBusy(action); setMsg(''); try{ await fn(); await qc.invalidateQueries({queryKey:['production',id]}); setMsg(action+' completed.') } catch(e:any){ setMsg(e.message || String(e)) } finally { setBusy('') } }

  const generate = () => run('Generation', ()=>api(`/projects/${id}/production/generate`, {method:'POST', body: JSON.stringify({resume:true})}))
  const forceGenerate = () => run('Regeneration', ()=>api(`/projects/${id}/production/generate`, {method:'POST', body: JSON.stringify({force:true, resume:false})}))

  const saveStrategy = (patch:any) => run('Strategy save', ()=>api(`/production/strategies/${strategy.id}`, {method:'PUT', body: JSON.stringify(patch)}))
  const saveScene = (sceneId:string, patch:any) => run('Scene save', ()=>api(`/production/scenes/${sceneId}`, {method:'PUT', body: JSON.stringify(patch)}))
  const saveShot = (shotId:string, patch:any) => run('Shot save', ()=>api(`/production/shots/${shotId}`, {method:'PUT', body: JSON.stringify(patch)}))
  const addScene = () => run('Add scene', ()=>api(`/projects/${id}/production/scenes`, {method:'POST', body: JSON.stringify({title:'New scene', summary:'', scene_number: scenes.length+1})}))
  const addShot = () => selectedScene && run('Add shot', ()=>api(`/production/scenes/${selectedScene.id}/shots`, {method:'POST', body: JSON.stringify({title:'New shot', shot_number: sceneShots.length+1})}))
  const delScene = (sceneId:string) => run('Delete scene', ()=>api(`/production/scenes/${sceneId}`, {method:'DELETE'}))
  const delShot = (shotId:string) => run('Delete shot', ()=>api(`/production/shots/${shotId}`, {method:'DELETE'}))
  const regenScene = (sceneId:string) => run('Scene regeneration', ()=>api(`/production/scenes/${sceneId}/regenerate`, {method:'POST', body:'{}'}))
  const regenShot = (shotId:string) => run('Shot regeneration', ()=>api(`/production/shots/${shotId}/regenerate`, {method:'POST', body:'{}'}))
  const runContinuity = () => data?.production_blueprint && run('Continuity check', ()=>api(`/production/${data.production_blueprint.id}/continuity/run`, {method:'POST'}))
  const approve = (kind:string, entityId:string) => run('Approval', ()=>api(`/production/${kind}/${entityId}/approve`, {method:'POST'}))
  const approveAll = () => data?.production_blueprint && run('Approve all', ()=>api(`/production/${data.production_blueprint.id}/approve-all`, {method:'POST'}))

  if(q.isLoading) return <div className="loading"><LoaderCircle className="spin" size={18}/> Loading production blueprint…</div>
  const bp = data?.production_blueprint
  const source = data?.source_creative_blueprint
  const sourceOk = source && !source.error && source.approval_status==='APPROVED'
  return <div className="production-director">
    <div className="title-row"><div><span className="eyebrow">PHASE 3</span><h1>Creative Director</h1><p>Convert the approved Creative Blueprint into a structured Production Blueprint. No media generation happens here.</p></div>
      <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
        <button className="primary" disabled={!!busy || !sourceOk} onClick={generate}><Play size={15}/> {busy==='Generation'?'Generating…':'Generate / Resume'}</button>
        <button className="secondary" disabled={!!busy || !sourceOk} onClick={forceGenerate}><RefreshCw size={15}/> Regenerate</button>
        {bp && <button className="secondary" disabled={!!busy} onClick={approveAll}><ShieldCheck size={15}/> Approve All</button>}
      </div>
    </div>
    {msg && <div className="panel" style={{marginBottom:12}}>{msg}</div>}
    <div className="panel" style={{marginBottom:12}}>
      <div className="panel-head"><h2>Source & status</h2>{bp && <Badge status={bp.approval_status}/>}</div>
      {!sourceOk ? <div className="empty">Phase 2 Creative Blueprint must be approved before Phase 3. {source?.error ? <span>{typeof source.error==='string'?source.error:JSON.stringify(source.error)}</span> : null} <div style={{marginTop:8}}><NavLink className="text-link" to={`/projects/${id}/intelligence`}>Open Review Intelligence →</NavLink></div></div>
      : <div className="resource-line">
          <span>Creative Blueprint <b>v{source.version} / {source.approval_status}</b></span>
          <span>Production Blueprint <b>{bp ? `v${bp.current_version} / ${bp.validation_status}` : 'Not generated'}</b></span>
          <span>Latest run <b>{data?.latest_run ? `${data.latest_run.status} (${data.latest_run.current_stage})` : 'None'}</b></span>
        </div>}
      {data?.latest_run?.stages?.length ? <div style={{display:'flex',gap:8,flexWrap:'wrap',marginTop:10}}>{data.latest_run.stages.map((s:any)=><span key={s.stage_name} className={'pill '+(s.status==='COMPLETED'?'good':s.status==='FAILED'?'bad':'')}>{s.stage_name}: {s.status}</span>)}</div> : null}
    </div>

    <div style={{display:'flex',gap:8,flexWrap:'wrap',marginBottom:12}}>
      {tabs.map(t=><button key={t} className={tab===t?'primary':'secondary'} onClick={()=>setTab(t)}>{t}</button>)}
    </div>

    {tab==='Production Strategy' && <StrategyTab strategy={strategy} onSave={saveStrategy} onApprove={()=>strategy&&approve('strategies',strategy.id)} busy={!!busy}/>}
    {tab==='Narrative Structure' && <SequencesTab sequences={sequences} onApprove={(sid:string)=>approve('sequences',sid)}/>} 
    {tab==='Scene Breakdown' && <ScenesTab scenes={scenes} selected={selectedScene} onSelect={setSelScene} onSave={saveScene} onAdd={addScene} onDelete={delScene} onRegen={regenScene} onApprove={(sid:string)=>approve('scenes',sid)} busy={!!busy}/>} 
    {tab==='Shot Breakdown' && <ShotsTab scene={selectedScene} shots={sceneShots} selectedShot={selectedShot} onSelectShot={setSelShot} onSave={saveShot} onAdd={addShot} onDelete={delShot} onRegen={regenShot} onApprove={(sid:string)=>approve('shots',sid)} busy={!!busy}/>} 
    {tab==='Camera Direction' && <CineTab shots={sceneShots} cines={cines.filter((x:any)=>x.scene_id===selectedScene?.id)} scene={selectedScene}/>} 
    {tab==='Character Performance' && <PerfTab shots={sceneShots} perfs={perfs.filter((x:any)=>x.scene_id===selectedScene?.id)} scene={selectedScene}/>} 
    {tab==='Continuity' && <ContinuityTab continuity={continuity} onRun={runContinuity} onApprove={(cid:string)=>approve('continuity',cid)} busy={!!busy}/>} 
    {tab==='Asset Requirements' && <AssetsTab assets={assets} onApprove={(aid:string)=>approve('asset-requirements',aid)}/>} 
    {tab==='Production Review' && <ReviewTab data={data} onApproveAll={approveAll} />} 
  </div>
}

function StrategyTab({strategy,onSave,onApprove,busy}:{strategy:any;onSave:(p:any)=>void;onApprove:()=>void;busy:boolean}){
  const [f,setF]=useState<any>(null)
  useEffect(()=>{ setF(strategy ? {...strategy, colour_palette: qstr(strategy.colour_palette), production_constraints:qstr(strategy.production_constraints), creative_assumptions:qstr(strategy.creative_assumptions)} : null) },[strategy?.id, strategy?.version])
  if(!strategy || !f) return <div className="panel"><div className="empty">No production strategy yet. Generate Phase 3 first.</div></div>
  const set=(k:string,v:any)=>setF({...f,[k]:v})
  return <section className="panel"><div className="panel-head"><div><h2>Production Strategy</h2><p className="muted">Production-level creative direction for this blueprint.</p></div><div style={{display:'flex',gap:8}}><Badge status={strategy.approval_status}/><button className="secondary" disabled={busy} onClick={onApprove}><CheckCircle2 size={14}/> Approve</button></div></div>
    <div className="form-grid">
      <Field label="Production type" value={f.production_type} onChange={v=>set('production_type',v)}/>
      <Field label="Format" value={f.format} onChange={v=>set('format',v)}/>
      <Field label="Target audience" value={f.target_audience} onChange={v=>set('target_audience',v)}/>
      <Field label="Target duration" value={f.target_duration} onChange={v=>set('target_duration',v)}/>
      <Field label="Aspect ratio" value={f.aspect_ratio} onChange={v=>set('aspect_ratio',v)}/>
      <Field label="Narrative pacing" value={f.narrative_pacing} onChange={v=>set('narrative_pacing',v)}/>
      <Field label="Scene complexity" value={f.scene_complexity} onChange={v=>set('scene_complexity',v)}/>
      <Field label="Emotional tone" value={f.emotional_tone} onChange={v=>set('emotional_tone',v)}/>
    </div>
    <Field label="Visual style" value={f.visual_style} onChange={v=>set('visual_style',v)} area/>
    <Field label="Art direction" value={f.art_direction} onChange={v=>set('art_direction',v)} area/>
    <Field label="Cinematic language" value={f.cinematic_language} onChange={v=>set('cinematic_language',v)} area/>
    <Field label="Lighting direction" value={f.lighting_direction} onChange={v=>set('lighting_direction',v)} area/>
    <Field label="Camera philosophy" value={f.camera_philosophy} onChange={v=>set('camera_philosophy',v)} area/>
    <div className="form-grid">
      <Field label="Colour palette (comma separated)" value={f.colour_palette} onChange={v=>set('colour_palette',v)}/>
      <Field label="Production constraints (comma separated)" value={f.production_constraints} onChange={v=>set('production_constraints',v)}/>
    </div>
    <Field label="Creative assumptions (comma separated)" value={f.creative_assumptions} onChange={v=>set('creative_assumptions',v)} area/>
    <div className="form-actions"><button className="primary" disabled={busy} onClick={()=>onSave({...f, colour_palette:arr(f.colour_palette), production_constraints:arr(f.production_constraints), creative_assumptions:arr(f.creative_assumptions)})}><Save size={14}/> Save strategy</button></div>
  </section>
}

function SequencesTab({sequences,onApprove}:{sequences:any[];onApprove:(id:string)=>void}){
  if(!sequences.length) return <div className="panel"><div className="empty">No narrative sequences yet.</div></div>
  return <section className="panel"><div className="panel-head"><h2>Narrative Structure</h2></div>
    {sequences.map((s:any)=><div key={s.id} className="project-row" style={{alignItems:'flex-start'}}>
      <div style={{flex:1}}>
        <b>Seq {s.sequence_number}: {s.title}</b> <Badge status={s.approval_status}/>
        <div className="muted" style={{marginTop:4}}>{s.act ? `Act: ${s.act} · `: ''}Events: {(s.event_ids||[]).length}</div>
        <p style={{margin:'6px 0'}}>{s.summary}</p>
        {s.dramatic_progression && <div className="small-note"><b>Dramatic:</b> {s.dramatic_progression}</div>}
        {s.emotional_progression && <div className="small-note"><b>Emotional:</b> {s.emotional_progression}</div>}
        <div className="small-note">Event IDs: {(s.event_ids||[]).join(', ') || 'None'}</div>
      </div>
      <button className="secondary" onClick={()=>onApprove(s.id)}>Approve</button>
    </div>)}
  </section>
}

function ScenesTab({scenes,selected,onSelect,onSave,onAdd,onDelete,onRegen,onApprove,busy}:{scenes:any[];selected:any;onSelect:(id:string)=>void;onSave:(id:string,p:any)=>void;onAdd:()=>void;onDelete:(id:string)=>void;onRegen:(id:string)=>void;onApprove:(id:string)=>void;busy:boolean}){
  const [f,setF]=useState<any>(null)
  useEffect(()=>{ setF(selected ? {...selected, source_event_ids:qstr(selected.source_event_ids), character_ids:qstr(selected.character_ids), object_ids:qstr(selected.object_ids), continuity_requirements:qstr(selected.continuity_requirements), source_evidence:qstr(selected.source_evidence)} : null) },[selected?.id, selected?.version])
  return <div className="grid2">
    <section className="panel"><div className="panel-head"><h2>Scene Breakdown</h2><button className="secondary" disabled={busy} onClick={onAdd}><Plus size={14}/> Add scene</button></div>
      {scenes.length? scenes.map((s:any)=><button key={s.id} className={"project-row"} style={{width:'100%',textAlign:'left',border:selected?.id===s.id?'2px solid #6d5efc':'1px solid transparent'}} onClick={()=>onSelect(s.id)}>
        <div style={{flex:1}}>
          <b>#{s.scene_number} {s.title}</b> <Badge status={s.approval_status}/>
          <div className="muted">Location: {s.location_id || '—'} · {s.estimated_duration_seconds || 0}s · Characters: {(s.character_ids||[]).length}</div>
          <div className="small-note">{s.summary || s.purpose}</div>
        </div>
      </button>) : <div className="empty">No scenes yet.</div>}
    </section>
    <section className="panel"><div className="panel-head"><h2>Scene detail</h2>{selected && <div style={{display:'flex',gap:8}}><button className="secondary" disabled={busy} onClick={()=>onApprove(selected.id)}>Approve</button><button className="secondary" disabled={busy} onClick={()=>onRegen(selected.id)}><RefreshCw size={14}/> Regenerate</button><button className="secondary" disabled={busy} onClick={()=>onDelete(selected.id)}><Trash2 size={14}/> Delete</button></div>}</div>
      {!selected || !f ? <div className="empty">Select a scene.</div> : <>
        <div className="form-grid">
          <Field label="Scene number" value={f.scene_number} onChange={v=>setF({...f,scene_number:Number(v||0)})}/>
          <Field label="Title" value={f.title} onChange={v=>setF({...f,title:v})}/>
          <Field label="Interior/Exterior" value={f.interior_exterior} onChange={v=>setF({...f,interior_exterior:v})}/>
          <Field label="Time of day" value={f.time_of_day} onChange={v=>setF({...f,time_of_day:v})}/>
          <Field label="Weather" value={f.weather} onChange={v=>setF({...f,weather:v})}/>
          <Field label="Duration (sec)" value={f.estimated_duration_seconds} onChange={v=>setF({...f,estimated_duration_seconds:Number(v||0)})}/>
          <Field label="Location ID" value={f.location_id||''} onChange={v=>setF({...f,location_id:v||null})}/>
          <Field label="Complexity" value={f.production_complexity} onChange={v=>setF({...f,production_complexity:v})}/>
        </div>
        <Field label="Purpose" value={f.purpose} onChange={v=>setF({...f,purpose:v})} area/>
        <Field label="Summary" value={f.summary} onChange={v=>setF({...f,summary:v})} area/>
        <Field label="Main action" value={f.main_action} onChange={v=>setF({...f,main_action:v})} area/>
        <Field label="Emotional objective" value={f.emotional_objective} onChange={v=>setF({...f,emotional_objective:v})}/>
        <Field label="Visual description" value={f.visual_description} onChange={v=>setF({...f,visual_description:v})} area/>
        <Field label="Scene opening" value={f.scene_opening} onChange={v=>setF({...f,scene_opening:v})}/>
        <Field label="Scene ending" value={f.scene_ending} onChange={v=>setF({...f,scene_ending:v})}/>
        <Field label="Source event IDs (comma separated)" value={f.source_event_ids} onChange={v=>setF({...f,source_event_ids:v})}/>
        <Field label="Character IDs (comma separated)" value={f.character_ids} onChange={v=>setF({...f,character_ids:v})}/>
        <Field label="Object IDs (comma separated)" value={f.object_ids} onChange={v=>setF({...f,object_ids:v})}/>
        <Field label="Continuity requirements (comma separated)" value={f.continuity_requirements} onChange={v=>setF({...f,continuity_requirements:v})}/>
        <Field label="Source evidence (comma separated)" value={f.source_evidence} onChange={v=>setF({...f,source_evidence:v})}/>
        <div className="form-actions"><button className="primary" disabled={busy} onClick={()=>onSave(selected.id,{...f, scene_number:Number(f.scene_number||0), estimated_duration_seconds:Number(f.estimated_duration_seconds||0), source_event_ids:arr(f.source_event_ids), character_ids:arr(f.character_ids), object_ids:arr(f.object_ids), continuity_requirements:arr(f.continuity_requirements), source_evidence:arr(f.source_evidence)})}><Save size={14}/> Save scene</button></div>
      </>}
    </section>
  </div>
}

function ShotsTab({scene,shots,selectedShot,onSelectShot,onSave,onAdd,onDelete,onRegen,onApprove,busy}:{scene:any;shots:any[];selectedShot:any;onSelectShot:(id:string)=>void;onSave:(id:string,p:any)=>void;onAdd:()=>void;onDelete:(id:string)=>void;onRegen:(id:string)=>void;onApprove:(id:string)=>void;busy:boolean}){
  const [f,setF]=useState<any>(null)
  useEffect(()=>{ setF(selectedShot ? {...selectedShot, character_ids:qstr(selectedShot.character_ids), character_actions:qstr(selectedShot.character_actions), character_expressions:qstr(selectedShot.character_expressions), object_ids:qstr(selectedShot.object_ids), continuity_requirements:qstr(selectedShot.continuity_requirements)} : null) },[selectedShot?.id, selectedShot?.version])
  return <div className="grid2">
    <section className="panel"><div className="panel-head"><div><h2>Shot Breakdown</h2><p className="muted">{scene ? `Scene ${scene.scene_number}: ${scene.title}` : 'Select a scene in Scene Breakdown first.'}</p></div><button className="secondary" disabled={busy || !scene} onClick={onAdd}><Plus size={14}/> Add shot</button></div>
      {shots.length? shots.map((s:any)=><button key={s.id} style={{width:'100%',textAlign:'left',border:selectedShot?.id===s.id?'2px solid #6d5efc':'1px solid transparent'}} className="project-row" onClick={()=>onSelectShot(s.id)}>
        <div style={{flex:1}}><b>#{s.shot_number} {s.title}</b> <Badge status={s.approval_status}/><div className="muted">{s.shot_type} · {s.camera_angle} · {s.estimated_duration_seconds||0}s</div><div className="small-note">{s.subject || s.purpose}</div></div>
      </button>) : <div className="empty">No shots for this scene.</div>}
    </section>
    <section className="panel"><div className="panel-head"><h2>Shot detail</h2>{selectedShot && <div style={{display:'flex',gap:8}}><button className="secondary" disabled={busy} onClick={()=>onApprove(selectedShot.id)}>Approve</button><button className="secondary" disabled={busy} onClick={()=>onRegen(selectedShot.id)}><RefreshCw size={14}/> Regenerate</button><button className="secondary" disabled={busy} onClick={()=>onDelete(selectedShot.id)}><Trash2 size={14}/> Delete</button></div>}</div>
      {!selectedShot || !f ? <div className="empty">Select a shot.</div> : <>
        <div className="form-grid">
          <Field label="Shot number" value={f.shot_number} onChange={v=>setF({...f,shot_number:Number(v||0)})}/>
          <Field label="Title" value={f.title} onChange={v=>setF({...f,title:v})}/>
          <Field label="Shot type" value={f.shot_type} onChange={v=>setF({...f,shot_type:v})}/>
          <Field label="Camera angle" value={f.camera_angle} onChange={v=>setF({...f,camera_angle:v})}/>
          <Field label="Camera movement" value={f.camera_movement} onChange={v=>setF({...f,camera_movement:v})}/>
          <Field label="Lens suggestion" value={f.lens_suggestion} onChange={v=>setF({...f,lens_suggestion:v})}/>
          <Field label="Framing" value={f.framing} onChange={v=>setF({...f,framing:v})}/>
          <Field label="Duration (sec)" value={f.estimated_duration_seconds} onChange={v=>setF({...f,estimated_duration_seconds:Number(v||0)})}/>
          <Field label="Subject" value={f.subject} onChange={v=>setF({...f,subject:v})}/>
          <Field label="Subject position" value={f.subject_position} onChange={v=>setF({...f,subject_position:v})}/>
          <Field label="Location ID" value={f.location_id||''} onChange={v=>setF({...f,location_id:v||null})}/>
          <Field label="Transition" value={f.transition} onChange={v=>setF({...f,transition:v})}/>
        </div>
        <Field label="Purpose" value={f.purpose} onChange={v=>setF({...f,purpose:v})} area/>
        <Field label="Visual description" value={f.visual_description} onChange={v=>setF({...f,visual_description:v})} area/>
        <Field label="Composition" value={f.composition} onChange={v=>setF({...f,composition:v})}/>
        <Field label="Lighting" value={f.lighting} onChange={v=>setF({...f,lighting:v})}/>
        <Field label="Background" value={f.background} onChange={v=>setF({...f,background:v})}/>
        <Field label="Foreground" value={f.foreground} onChange={v=>setF({...f,foreground:v})}/>
        <Field label="Character IDs (comma separated)" value={f.character_ids} onChange={v=>setF({...f,character_ids:v})}/>
        <Field label="Character actions (comma separated)" value={f.character_actions} onChange={v=>setF({...f,character_actions:v})}/>
        <Field label="Character expressions (comma separated)" value={f.character_expressions} onChange={v=>setF({...f,character_expressions:v})}/>
        <Field label="Object IDs (comma separated)" value={f.object_ids} onChange={v=>setF({...f,object_ids:v})}/>
        <Field label="Dialogue reference" value={f.dialogue_reference} onChange={v=>setF({...f,dialogue_reference:v})}/>
        <Field label="Narration reference" value={f.narration_reference} onChange={v=>setF({...f,narration_reference:v})}/>
        <Field label="Entry condition" value={f.entry_condition} onChange={v=>setF({...f,entry_condition:v})}/>
        <Field label="Exit condition" value={f.exit_condition} onChange={v=>setF({...f,exit_condition:v})}/>
        <Field label="Generation prompt" value={f.generation_prompt} onChange={v=>setF({...f,generation_prompt:v})} area/>
        <Field label="Continuity requirements (comma separated)" value={f.continuity_requirements} onChange={v=>setF({...f,continuity_requirements:v})}/>
        <div className="form-actions"><button className="primary" disabled={busy} onClick={()=>onSave(selectedShot.id,{...f, shot_number:Number(f.shot_number||0), estimated_duration_seconds:Number(f.estimated_duration_seconds||0), character_ids:arr(f.character_ids), character_actions:arr(f.character_actions), character_expressions:arr(f.character_expressions), object_ids:arr(f.object_ids), continuity_requirements:arr(f.continuity_requirements)})}><Save size={14}/> Save shot</button></div>
      </>}
    </section>
  </div>
}

function CineTab({scene,shots,cines}:{scene:any;shots:any[];cines:any[]}){
  if(!scene) return <div className="panel"><div className="empty">Select a scene first.</div></div>
  return <section className="panel"><div className="panel-head"><h2>Camera Direction</h2><p className="muted">Scene {scene.scene_number}: {scene.title}</p></div>
    {shots.map((s:any)=>{ const d=cines.find((c:any)=>c.shot_id===s.id) || cines.find((c:any)=>!c.shot_id); return <div key={s.id} className="project-row" style={{alignItems:'flex-start'}}><div style={{flex:1}}><b>Shot {s.shot_number}: {s.title}</b><div className="muted">{s.shot_type} · {s.camera_angle} · {s.camera_movement} · lens {s.lens_suggestion}</div>
      <div className="small-note">Composition: {s.composition || d?.composition || '—'}</div>
      <div className="small-note">Lighting: {s.lighting || d?.lighting || '—'} · Focus: {d?.focus || '—'} · DOF: {d?.depth_of_field || '—'}</div>
      <div className="small-note">Narrative justification: {d?.narrative_justification || '—'}</div>
      <div className="small-note">Emotional justification: {d?.emotional_justification || '—'}</div>
    </div></div> })}
    {!shots.length && <div className="empty">No shots yet.</div>}
  </section>
}

function PerfTab({scene,shots,perfs}:{scene:any;shots:any[];perfs:any[]}){
  if(!scene) return <div className="panel"><div className="empty">Select a scene first.</div></div>
  return <section className="panel"><div className="panel-head"><h2>Character Performance</h2><p className="muted">Scene {scene.scene_number}: {scene.title}</p></div>
    {perfs.length? perfs.map((p:any)=>{ const shot=shots.find((s:any)=>s.id===p.shot_id); return <div key={p.id} className="project-row" style={{alignItems:'flex-start'}}><div style={{flex:1}}><b>Character {p.character_id}</b> {shot ? <span className="muted">· Shot {shot.shot_number}</span> : <span className="muted">· Scene-level</span>} <Badge status={p.approval_status}/>
      <div className="small-note">Action: {p.physical_action || '—'} · Expression: {p.facial_expression || '—'} · Emotion: {p.emotion || '—'} ({p.emotional_intensity || '—'})</div>
      <div className="small-note">Body language: {p.body_language || '—'} · Gesture: {p.gesture || '—'} · Eye: {p.eye_direction || '—'}</div>
      <div className="small-note">Interactions: objects: {p.interaction_with_objects || '—'}; characters: {p.interaction_with_characters || '—'}</div>
      <div className="small-note">Notes: {p.performance_notes || '—'}</div>
    </div></div> }) : <div className="empty">No performance records yet.</div>}
  </section>
}

function ContinuityTab({continuity,onRun,onApprove,busy}:{continuity:any[];onRun:()=>void;onApprove:(id:string)=>void;busy:boolean}){
  return <section className="panel"><div className="panel-head"><div><h2>Continuity</h2><p className="muted">Deterministic checks across adjacent scenes and shots.</p></div><button className="secondary" disabled={busy} onClick={onRun}><RefreshCw size={14}/> Run continuity checks</button></div>
    {continuity.length? continuity.map((c:any)=><div key={c.id} className="project-row" style={{alignItems:'flex-start'}}><div style={{flex:1}}><b>{c.category}</b> <span className={'pill '+(c.severity==='warning'?'bad':'')}>{c.severity}</span> <Badge status={c.approval_status}/><div style={{marginTop:6}}>{c.warning}</div><div className="small-note">{c.explanation}</div><div className="small-note">Suggested: {c.suggested_correction || '—'}</div></div><button className="secondary" onClick={()=>onApprove(c.id)}>Approve</button></div>) : <div className="empty">No continuity issues recorded.</div>}
  </section>
}

function AssetsTab({assets,onApprove}:{assets:any[];onApprove:(id:string)=>void}){
  return <section className="panel"><div className="panel-head"><h2>Production Asset Requirements</h2></div>
    {assets.length? assets.map((a:any)=><div key={a.id} className="project-row" style={{alignItems:'flex-start'}}><div style={{flex:1}}><b>{a.asset_category}</b> <span className="muted">· {a.canonical_entity_type} {a.canonical_entity_id||''}</span> <Badge status={a.approval_status}/><div className="small-note">{a.description}</div><div className="small-note">Scenes: {(a.required_scene_ids||[]).length} · Shots: {(a.required_shot_ids||[]).length} · Priority: {a.priority} · Reuse: {a.reuse_potential}</div><div className="small-note">Visual: {a.visual_characteristics || '—'}</div></div><button className="secondary" onClick={()=>onApprove(a.id)}>Approve</button></div>) : <div className="empty">No asset requirements yet.</div>}
  </section>
}

function ReviewTab({data,onApproveAll}:{data:any;onApproveAll:()=>void}){
  const p = data?.payload
  const v = p?.validation_report
  const bp = data?.production_blueprint
  return <section className="panel"><div className="panel-head"><div><h2>Production Review</h2><p className="muted">Validate and approve the complete Production Blueprint.</p></div>{bp && <button className="primary" onClick={onApproveAll}><ShieldCheck size={14}/> Approve All</button>}</div>
    {!p ? <div className="empty">No production blueprint version yet.</div> : <>
      <div className="resource-line">
        <span>Blueprint <b>v{p.version_information?.current_version}</b></span>
        <span>Validation <b>{v?.status}</b></span>
        <span>Scenes <b>{(p.scene_registry||[]).length}</b></span>
        <span>Shots <b>{(p.shot_registry||[]).length}</b></span>
      </div>
      <div style={{marginTop:12}}><b>Validation errors</b>{v?.errors?.length ? <ul>{v.errors.map((e:string,i:number)=><li key={i}>{e}</li>)}</ul> : <div className="small-note">None</div>}</div>
      <div style={{marginTop:12}}><b>Warnings / unresolved</b>{(v?.warnings||[]).length || (p.unresolved_decisions||[]).length ? <ul>{[...(v?.warnings||[]), ...(p.unresolved_decisions||[])].map((e:string,i:number)=><li key={i}>{e}</li>)}</ul> : <div className="small-note">None</div>}</div>
      <div style={{marginTop:12}}><b>Source Creative Blueprint</b><div className="small-note">{p.source_creative_blueprint_reference?.id} v{p.source_creative_blueprint_reference?.version} ({p.source_creative_blueprint_reference?.approval_status})</div></div>
    </>}
  </section>
}
