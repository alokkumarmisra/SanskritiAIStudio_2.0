import json
from types import SimpleNamespace
from fastapi.testclient import TestClient
from app.main import app, Session
from app import creative_intelligence as ci

def test_focused_event_pass_captures_distinct_story_beats(monkeypatch):
 story='Anaya works in a laboratory. She discovers a problem. Ravi warns her. Anaya activates a device. The system fails. They repair it. The city returns to normal.'
 expected=['Anaya works in a laboratory.','She discovers a problem.','Ravi warns her.','Anaya activates a device.','The system fails.','They repair it.','The city returns to normal.']
 batch={'events':[{'title':x,'description':x,'source_text':x,'evidence':x,'confidence':.9,'classification':'EXPLICIT'} for x in expected]}
 monkeypatch.setattr(ci.httpx,'post',lambda *a,**k:SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'choices':[{'message':{'content':json.dumps(batch)}}]}))
 events=ci.extract_narrative_events(story,'available-local-model','unit-test')
 assert [x.title for x in events]==expected
 assert all(x.classification=='EXPLICIT' for x in events)

def test_relationship_pass_resolves_canonical_ids_and_entity_names(monkeypatch):
 with TestClient(app) as client:
  p=client.post('/api/v1/projects',json={'project_name':'Relationship pass','production_type':'STORY_FILM'}).json();pid=p['id']
  story='Anaya works in the research laboratory and uses a device.'
  source=client.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Story','content':story}).json()
  client.post(f"/api/v1/sources/{source['id']}/extract")
  with Session.begin() as s:
   analysis=ci.AnalysisSession(project_id=pid,model_id='mock-model',status='RUNNING',source_ids=json.dumps([source['id']]));s.add(analysis);s.flush();aid=analysis.id
  part=ci.AnalysisOut.model_validate({'characters':[{'name':'Anaya','evidence':'Anaya works in the research laboratory.'}], 'locations':[{'name':'research laboratory','aliases':['lab'],'evidence':'Anaya works in the research laboratory.'}], 'objects':[{'name':'device','evidence':'uses a device.'}]})
  ci.persist_entities(pid,source['id'],aid,part,0,story)
  result={'relationships':[{'source_entity_type':'CHARACTER','source_entity_id':'Anaya','source_name':'Anaya','target_entity_type':'LOCATION','target_entity_id':'research laboratory','target_name':'research laboratory','relationship_type':'WORKS_AT','evidence':'Anaya works in the research laboratory.','confidence':.9}]}
  monkeypatch.setattr(ci.httpx,'post',lambda *a,**k:SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'choices':[{'message':{'content':json.dumps(result)}}]}))
  saved=ci.extract_relationships(pid,source['id'],story,'available-local-model',aid)
  relationships=client.get(f'/api/v1/projects/{pid}/relationships').json()
  assert saved==1 and relationships[0]['relationship_type']=='WORKS_AT'

def test_cross_chunk_canonical_links_user_edits_and_blueprint_scope():
 with TestClient(app) as client:
  project=client.post('/api/v1/projects',json={'project_name':'Reconcile test','production_type':'STORY_FILM'}).json();pid=project['id']
  story=('Anaya works in a research laboratory. Anaya examines a mysterious device. Ravi warns Anaya. '
         'Anaya and Ravi investigate the city AI. Anaya repairs the central system.')
  source=client.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Story','content':story}).json()
  client.post(f"/api/v1/sources/{source['id']}/extract")
  with Session.begin() as s:
   analysis=ci.AnalysisSession(project_id=pid,model_id='mock-model',status='RUNNING',source_ids=json.dumps([source['id']]));s.add(analysis);s.flush();aid=analysis.id
  first=ci.AnalysisOut.model_validate({'characters':[{'name':'Anaya','aliases':['the engineer'],'evidence':'Anaya works in a research laboratory.'}],
   'locations':[{'name':'research laboratory','evidence':'Anaya works in a research laboratory.'}],
   'objects':[{'name':'mysterious device','aliases':['device'],'evidence':'Anaya examines a mysterious device.'}],
   'events':[{'title':'Anaya examines the device','description':'Anaya examines a mysterious device.','source_text':'Anaya examines a mysterious device.','characters':['Anaya','Ravi'],'location':'research laboratory','objects':['device'],'evidence':'Anaya examines a mysterious device.'}],
   'relationships':[{'source_type':'CHARACTER','source_name':'Anaya','target_type':'CHARACTER','target_name':'Ravi','relationship_type':'COLLABORATES_WITH','evidence':'Anaya and Ravi investigate the city AI.'}]})
  ci.persist_entities(pid,source['id'],aid,first,0,story)
  anaya=client.get(f'/api/v1/projects/{pid}/characters').json()[0]
  client.put(f"/api/v1/characters/{anaya['id']}",json={'attributes':{'appearance':'User approved blue coat'}})
  second=ci.AnalysisOut.model_validate({'characters':[{'name':'Anaya','aliases':['the engineer'],'evidence':'Anaya and Ravi investigate the city AI.'},{'name':'Ravi','aliases':['colleague'],'evidence':'Ravi warns Anaya.'}],
   'locations':[{'name':'research laboratory','evidence':'Anaya works in a research laboratory.'}],
   'objects':[{'name':'device','aliases':['mysterious device'],'evidence':'Anaya examines a mysterious device.'}],
   'events':[{'title':'Anaya examines the device','description':'Anaya examines a mysterious device.','source_text':'Anaya examines a mysterious device.','characters':['Anaya','Ravi'],'location':'research laboratory','objects':['device'],'evidence':'Anaya examines a mysterious device.'}]})
  ci.persist_entities(pid,source['id'],aid,second,1,story)
  report=ci.reconcile_project_entities(pid)
  chars=client.get(f'/api/v1/projects/{pid}/characters').json();locs=client.get(f'/api/v1/projects/{pid}/locations').json();objs=client.get(f'/api/v1/projects/{pid}/objects').json();events=client.get(f'/api/v1/projects/{pid}/events').json();rels=client.get(f'/api/v1/projects/{pid}/relationships').json()
  assert len(chars)==2 and len(locs)==1 and len(objs)==1 and len(events)==1
  assert next(x for x in chars if x['id']==anaya['id'])['attributes']['appearance']=='User approved blue coat'
  assert ('CHARACTER',next(x['id'] for x in chars if x['name']=='Ravi')) in {(x['entity_type'],x['entity_id']) for x in events[0]['entity_links']}
  assert len(rels)==1 and rels[0]['relationship_type']=='COLLABORATES_WITH'
  assert report['unresolved_relationships']==0
  with Session.begin() as s:
   row=s.get(ci.AnalysisSession,aid);row.status='APPROVED';row.completed_at=ci.utcnow()
   s.add(ci.AnalysisFeedback(project_id=pid,analysis_id=aid,entity_type='ANALYSIS',entity_id=aid,action='RESULT',comment=json.dumps({'summary':'Anaya investigates and repairs the AI.','characters':[x.model_dump() for x in first.characters]},ensure_ascii=False)))
  blueprint=client.post(f'/api/v1/projects/{pid}/blueprint/generate')
  assert blueprint.status_code==200,blueprint.text
  payload=blueprint.json()['payload']
  assert len(payload['characters'])==2 and len(payload['locations'])==1 and len(payload['objects'])==1 and len(payload['narrative_events'])==1
  assert payload['validation_status']!='VALID' or not payload['validation_report']['warnings']
