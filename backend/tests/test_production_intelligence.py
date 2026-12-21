import json
from fastapi.testclient import TestClient
from app.main import app
from app import creative_intelligence as ci
from app import production_intelligence as pi


def _setup_approved_blueprint(c, monkeypatch):
    p = c.post('/api/v1/projects', json={'project_name':'Phase3','production_type':'STORY_FILM'}).json(); pid=p['id']
    source=c.post(f'/api/v1/projects/{pid}/sources/text', json={'title':'Story','content':'A young engineer discovers a problem in a futuristic city and fixes the balance between humans and machines.'}).json()
    c.post(f"/api/v1/sources/{source['id']}/extract")
    result=ci.AnalysisOut.model_validate({
        'language':'English','content_classification':'science fiction story','main_subject':'Engineer fixes balance','summary':'A young engineer discovers a problem and fixes it.',
        'genre':[{'value':'science fiction','classification':'EXPLICIT','evidence':'futuristic city','confidence':.9}],
        'themes':[{'value':'balance','classification':'EXPLICIT','evidence':'balance between humans and machines','confidence':.9}],
        'characters':[{'name':'young engineer','role':'protagonist','attributes':{'age':'unknown'},'evidence':'A young engineer discovers','confidence':.95}],
        'locations':[{'name':'futuristic city','category':'city','description':'A city with machines','evidence':'futuristic city','confidence':.9}],
        'objects':[{'name':'intelligent machines','category':'technology','description':'Machines','importance':'high','evidence':'intelligent machines','confidence':.9}],
        'events':[
            {'title':'Engineer discovers problem','description':'The engineer discovers a problem.','source_text':'discovers a problem','characters':['young engineer'],'location':'futuristic city','objects':['intelligent machines'],'narrative_position':'setup','evidence':'discovers a problem','confidence':.9},
            {'title':'Engineer fixes balance','description':'The engineer fixes the balance.','source_text':'fixes the balance','characters':['young engineer'],'location':'futuristic city','objects':['intelligent machines'],'narrative_position':'resolution','evidence':'fixes the balance','confidence':.9}
        ],
        'relationships':[{'source_type':'CHARACTER','source_name':'young engineer','target_type':'OBJECT','target_name':'intelligent machines','relationship_type':'repairs','evidence':'fixes the balance','confidence':.8}],
        'unresolved_decisions':['Engineer appearance unknown.']
    })
    monkeypatch.setattr(ci,'available_models',lambda:['local-test-model'])
    monkeypatch.setattr(ci,'analyze_chunk',lambda *args:(result,result.model_dump_json()))
    monkeypatch.setattr(ci,'extract_relationships',lambda *args:0)
    run=c.post(f'/api/v1/projects/{pid}/analysis',json={'source_ids':[source['id']]}); assert run.status_code==200
    aid=run.json()['id']
    assert c.post(f'/api/v1/analysis/{aid}/approve').status_code==200
    bp=c.post(f'/api/v1/projects/{pid}/blueprint/generate'); assert bp.status_code==200
    assert c.post(f"/api/v1/blueprints/{bp.json()['id']}/approve").status_code==200
    cb=c.get(f'/api/v1/projects/{pid}/blueprint').json()
    payload=cb['versions'][0]['payload']
    return pid, payload


def _mock_generation(monkeypatch):
    monkeypatch.setattr(pi,'_available_models',lambda:['local-test-model'])
    monkeypatch.setattr(pi,'_resolve_model',lambda model_id: model_id or 'local-test-model')
    def fake_strategy(ctx, model):
        return {"production_type":"short film","format":"narrative short","target_audience":"general","target_duration":"60s","aspect_ratio":"16:9","visual_style":"cinematic sci-fi","art_direction":"clean futuristic","cinematic_language":"motivated camera","narrative_pacing":"steady","emotional_tone":"hopeful","colour_palette":["blue","silver"],"lighting_direction":"soft neon","camera_philosophy":"story first","scene_complexity":"moderate","production_constraints":["local models only"],"creative_assumptions":["Engineer appearance is designed later."]}
    def fake_sequences(ctx, strategy, model):
        ev=[e['id'] for e in ctx['narrative_events']]
        return [{"sequence_number":1,"title":"Discovery and Resolution","act":"Act 1","summary":"Problem discovered and solved.","purpose":"Cover full arc.","dramatic_progression":"problem to solution","emotional_progression":"concern to hope","conflict_progression":"imbalance resolved","event_ids":ev,"confidence":0.9}]
    def fake_scenes(ctx, strategy, sequence, model):
        evs=ctx['narrative_events']; char=ctx['characters'][0]['id']; loc=ctx['locations'][0]['id']; obj=ctx['objects'][0]['id']
        return [
            {"sequence_number":1,"scene_number":1,"title":"Discovery","purpose":"Show problem.","summary":"Engineer finds problem.","source_event_ids":[evs[0]['id']],"location_id":loc,"interior_exterior":"interior","time_of_day":"day","weather":"clear","character_ids":[char],"object_ids":[obj],"main_action":"discovers problem","emotional_objective":"concern","visual_description":"Engineer studies machines.","scene_opening":"Wide city view.","scene_ending":"Engineer looks alarmed.","estimated_duration_seconds":20,"continuity_requirements":["keep outfit"],"production_complexity":"moderate","source_evidence":["discovers a problem"],"confidence":0.9},
            {"sequence_number":1,"scene_number":2,"title":"Resolution","purpose":"Show fix.","summary":"Engineer restores balance.","source_event_ids":[evs[1]['id']],"location_id":loc,"interior_exterior":"interior","time_of_day":"day","weather":"clear","character_ids":[char],"object_ids":[obj],"main_action":"fixes balance","emotional_objective":"relief","visual_description":"Engineer repairs system.","scene_opening":"Engineer works.","scene_ending":"Calm restored.","estimated_duration_seconds":20,"continuity_requirements":["same outfit"],"production_complexity":"moderate","source_evidence":["fixes the balance"],"confidence":0.9}
        ]
    def fake_shots(ctx, strategy, scene, model):
        char=(scene.get('character_ids') or [None])[0]; loc=scene.get('location_id'); obj=(scene.get('object_ids') or [None])[0]
        return [
            {"shot_number":1,"title":"Establishing","purpose":"Establish scene.","shot_type":"Establishing Shot","camera_angle":"eye level","camera_movement":"static","lens_suggestion":"35mm","framing":"wide","subject":scene['title'],"subject_position":"center","character_ids":[char] if char else [],"character_actions":["stands"],"character_expressions":["focused"],"location_id":loc,"object_ids":[obj] if obj else [],"background":"city","foreground":"console","lighting":"soft neon","composition":"rule of thirds","visual_description":scene['visual_description'],"dialogue_reference":"","narration_reference":"","estimated_duration_seconds":5,"entry_condition":"scene opens","exit_condition":"focus shifts","transition":"cut","generation_prompt":scene['visual_description'],"continuity_requirements":[]},
            {"shot_number":2,"title":"Action close","purpose":"Show action.","shot_type":"Medium Close-Up","camera_angle":"eye level","camera_movement":"static","lens_suggestion":"50mm","framing":"medium close","subject":"engineer action","subject_position":"center","character_ids":[char] if char else [],"character_actions":[scene['main_action']],"character_expressions":["determined"],"location_id":loc,"object_ids":[obj] if obj else [],"background":"machines","foreground":"hands","lighting":"soft neon","composition":"centered","visual_description":scene['main_action'],"dialogue_reference":"","narration_reference":"","estimated_duration_seconds":5,"entry_condition":"focus shifts","exit_condition":"scene ends","transition":"cut","generation_prompt":scene['main_action'],"continuity_requirements":[]}
        ]
    def fake_perfs(ctx, scene, shots, model):
        cid=(scene.get('character_ids') or [None])[0]
        if not cid: return []
        return [{"shot_number":1,"character_id":cid,"character_position":"center","physical_action":"observes","facial_expression":"focused","body_language":"tense","gesture":"points","eye_direction":"forward","emotion":"concern","emotional_intensity":"medium","dialogue_delivery":"","interaction_with_objects":"touches console","interaction_with_characters":"","performance_notes":"grounded","confidence":0.8}]
    def fake_cine(ctx, strategy, scene, shots, model):
        return [{"shot_number":1,"camera_angle":"eye level","camera_height":"eye","camera_movement":"static","camera_distance":"wide","lens_characteristics":"natural","focal_length_suggestion":"35mm","depth_of_field":"moderate","composition":"rule of thirds","lighting":"soft neon","contrast":"medium","colour_treatment":"cool","focus":"subject","visual_emphasis":"engineer","narrative_justification":"establish context","emotional_justification":"sets mood"}]
    monkeypatch.setattr(pi,'generate_production_strategy',fake_strategy)
    monkeypatch.setattr(pi,'generate_narrative_sequences',fake_sequences)
    monkeypatch.setattr(pi,'generate_scenes_for_sequence',fake_scenes)
    monkeypatch.setattr(pi,'generate_shots_for_scene',fake_shots)
    monkeypatch.setattr(pi,'generate_performances_for_scene',fake_perfs)
    monkeypatch.setattr(pi,'generate_cinematography_for_scene',fake_cine)

def test_phase3_generate_and_blueprint(monkeypatch):
    with TestClient(app) as c:
        pid, payload = _setup_approved_blueprint(c, monkeypatch)
        _mock_generation(monkeypatch)
        r=c.post(f'/api/v1/projects/{pid}/production/generate', json={})
        assert r.status_code==200, r.text
        body=r.json()
        assert body['payload']['production_strategy']['production_type']=='short film'
        seqs=body['payload']['sequence_registry']
        assert len(seqs)==1
        event_ids={e['id'] for e in payload['narrative_events']}
        assert set(seqs[0]['event_ids'])==event_ids
        scenes=body['payload']['scene_registry']
        shots=body['payload']['shot_registry']
        assert len(scenes)==2
        assert len(shots)==4
        # entity refs preserved
        char_id=payload['characters'][0]['id']
        assert char_id in scenes[0]['character_ids']
        assert all(s['source_event_ids'] for s in scenes)
        # continuity/assets present
        assert 'continuity_requirements' in body['payload']
        assert len(body['payload']['production_asset_requirements']) >= 3
        # persisted
        g=c.get(f'/api/v1/projects/{pid}/production')
        assert g.status_code==200
        assert g.json()['production_blueprint']['current_version']>=1


def test_phase3_edit_approve_and_approve_all(monkeypatch):
    with TestClient(app) as c:
        pid, payload = _setup_approved_blueprint(c, monkeypatch)
        _mock_generation(monkeypatch)
        gen=c.post(f'/api/v1/projects/{pid}/production/generate', json={}).json()
        bp_id=gen['blueprint_id']
        scene=gen['payload']['scene_registry'][0]
        # edit scene
        up=c.put(f"/api/v1/production/scenes/{scene['id']}", json={'title':'Discovery updated','approval_status':'DRAFT'})
        assert up.status_code==200
        assert up.json()['title']=='Discovery updated'
        # edit shot
        shot=gen['payload']['shot_registry'][0]
        us=c.put(f"/api/v1/production/shots/{shot['id']}", json={'shot_type':'Wide Shot','camera_angle':'high angle'})
        assert us.status_code==200
        assert us.json()['shot_type']=='Wide Shot'
        # individual approvals
        assert c.post(f"/api/v1/production/strategies/{gen['payload']['production_strategy']['id']}/approve").status_code==200
        assert c.post(f"/api/v1/production/sequences/{gen['payload']['sequence_registry'][0]['id']}/approve").status_code==200
        # approve all
        aa=c.post(f'/api/v1/production/{bp_id}/approve-all')
        assert aa.status_code==200, aa.text
        body=aa.json()
        assert body['blueprint_status']=='APPROVED'
        assert body['blocked']==[]
        # versioned payload marked approved
        g=c.get(f'/api/v1/production/{bp_id}').json()
        assert g['approval_status']=='APPROVED'


def test_phase3_validation_blocks_approve_all(monkeypatch):
    with TestClient(app) as c:
        pid, payload = _setup_approved_blueprint(c, monkeypatch)
        _mock_generation(monkeypatch)
        gen=c.post(f'/api/v1/projects/{pid}/production/generate', json={}).json()
        bp_id=gen['blueprint_id']
        # create invalid state by deleting all shots from a scene via direct DB? easier delete via API then ensure validation catches
        # delete one shot is fine, but scene must have shots; delete both shots of scene 1
        scene1=gen['payload']['scene_registry'][0]
        shots=[s for s in gen['payload']['shot_registry'] if s['scene_id']==scene1['id']]
        for s in shots:
            d=c.delete(f"/api/v1/production/shots/{s['id']}")
            assert d.status_code==200
        aa=c.post(f'/api/v1/production/{bp_id}/approve-all')
        assert aa.status_code==200
        body=aa.json()
        assert body['blocked']
        assert body['validation']['status']=='INVALID'


def test_phase3_regenerate_scene_preserves_other_approved(monkeypatch):
    with TestClient(app) as c:
        pid, payload = _setup_approved_blueprint(c, monkeypatch)
        _mock_generation(monkeypatch)
        gen=c.post(f'/api/v1/projects/{pid}/production/generate', json={}).json()
        scenes=gen['payload']['scene_registry']
        # approve scene 2
        assert c.post(f"/api/v1/production/scenes/{scenes[1]['id']}/approve").status_code==200
        # regenerate scene 1
        r=c.post(f"/api/v1/production/scenes/{scenes[0]['id']}/regenerate", json={})
        assert r.status_code==200, r.text
        g=c.get(f'/api/v1/projects/{pid}/production').json()
        scene2=[s for s in g['components']['scenes'] if s['id']==scenes[1]['id']][0]
        assert scene2['approval_status']=='APPROVED'
        assert scene2['title']==scenes[1]['title']


def test_phase3_requires_approved_phase2(monkeypatch):
    with TestClient(app) as c:
        p=c.post('/api/v1/projects', json={'project_name':'NoBP','production_type':'STORY_FILM'}).json(); pid=p['id']
        r=c.post(f'/api/v1/projects/{pid}/production/generate', json={})
        assert r.status_code==409
