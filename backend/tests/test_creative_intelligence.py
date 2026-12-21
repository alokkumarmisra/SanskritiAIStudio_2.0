import json
from fastapi.testclient import TestClient
from app.main import app
from app import creative_intelligence as ci

def test_mock_analysis_blueprint_and_correction(monkeypatch):
 with TestClient(app) as c:
  p=c.post('/api/v1/projects',json={'project_name':'Sample acceptance','production_type':'STORY_FILM'}).json();pid=p['id']
  story=('In the year 2050, the world has changed dramatically. Intelligent machines manage cities, autonomous vehicles move through futuristic streets, and humans live alongside advanced artificial intelligence. A young engineer discovers an unexpected problem that threatens the balance between humans and machines. She must uncover its origin and find a solution.')
  source=c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Sample story','content':story}).json()
  c.post(f"/api/v1/sources/{source['id']}/extract")
  result=ci.AnalysisOut.model_validate({'language':'English','content_classification':'science fiction story','main_subject':'A young engineer confronts a threat to human-machine balance','summary':story,'genre':[{'value':'science fiction','classification':'EXPLICIT','evidence':'year 2050','confidence':.95}], 'themes':[{'value':'human and machine balance','classification':'EXPLICIT','evidence':'balance between humans and machines','confidence':.9}], 'characters':[{'name':'young engineer','role':'protagonist','attributes':{'age':'unknown','appearance':'unknown'},'evidence':'A young engineer discovers an unexpected problem','confidence':.95}], 'locations':[{'name':'futuristic city','category':'city','description':'A city managed by intelligent machines and travelled by autonomous vehicles','evidence':'Intelligent machines manage cities','confidence':.9}], 'objects':[{'name':'intelligent machines','category':'technology','description':'Machines that manage cities','importance':'high','evidence':'Intelligent machines manage cities','confidence':.9},{'name':'autonomous vehicles','category':'vehicle','description':'Autonomous vehicles move through futuristic streets','importance':'medium','evidence':'autonomous vehicles move through futuristic streets','confidence':.9}], 'events':[{'title':'Engineer discovers a threat','description':'A young engineer discovers an unexpected problem threatening human-machine balance.','source_text':'A young engineer discovers an unexpected problem that threatens the balance between humans and machines.','characters':['young engineer'],'location':'futuristic city','objects':['intelligent machines'],'narrative_position':'conflict','evidence':'A young engineer discovers an unexpected problem','confidence':.9}], 'relationships':[{'source_type':'CHARACTER','source_name':'young engineer','target_type':'OBJECT','target_name':'intelligent machines','relationship_type':'investigates','evidence':'She must uncover its origin','confidence':.6}], 'unresolved_decisions':['Engineer name and physical appearance are unknown.']})
  monkeypatch.setattr(ci,'available_models',lambda:['local-test-model'])
  monkeypatch.setattr(ci,'analyze_chunk',lambda *args:(result,result.model_dump_json()))
  monkeypatch.setattr(ci,'extract_relationships',lambda *args:0)
  run=c.post(f'/api/v1/projects/{pid}/analysis',json={'source_ids':[source['id']]})
  assert run.status_code==200,run.text
  aid=run.json()['id'];assert run.json()['summary']['characters'][0]['name']=='young engineer'
  assert c.get(f'/api/v1/projects/{pid}/assets').json()
  assert c.get(f'/api/v1/projects/{pid}/relationships').json()
  assert c.get(f'/api/v1/projects/{pid}/events').json()[0]['entity_links']
  assert c.get(f'/api/v1/projects/{pid}/characters').json()[0]['attributes']['age']=='unknown'
  assert c.post(f'/api/v1/analysis/{aid}/approve').status_code==200
  bp=c.post(f'/api/v1/projects/{pid}/blueprint/generate')
  assert bp.status_code==200,bp.text
  assert len(bp.json()['payload']['characters'])==1
  assert c.post(f"/api/v1/blueprints/{bp.json()['id']}/approve").json()['approval_status']=='APPROVED'
  restored=c.post(f"/api/v1/blueprints/{bp.json()['id']}/versions",json={'version':1})
  assert restored.status_code==200
  char=c.get(f'/api/v1/projects/{pid}/characters').json()[0]
  edited=c.put(f"/api/v1/characters/{char['id']}",json={'name':'The engineer','approval_status':'APPROVED'})
  assert edited.status_code==200 and edited.json()['name']=='The engineer'

def test_approve_and_reject_extraction_records_for_every_entity_type():
 with TestClient(app) as c:
  pid=c.post('/api/v1/projects',json={'project_name':'Approve records','production_type':'STORY_FILM'}).json()['id']
  create=lambda kind,payload:c.post(f'/api/v1/projects/{pid}/{kind}',json=payload).json()['id']
  char=create('characters',{'name':'Asha','category':'protagonist','attributes':{},'source_refs':[]})
  loc=create('locations',{'name':'Market','category':'place','description':'A market','attributes':{},'source_refs':[]})
  obj=create('objects',{'name':'Lantern','category':'prop','description':'A lantern','attributes':{},'source_refs':[]})
  with ci.Session.begin() as s:
   event=ci.NarrativeEvent(project_id=pid,sequence_number=1,title='The discovery',description='Something happens');rel=ci.AssetRelationship(project_id=pid,source_entity_type='CHARACTER',source_entity_id=char,target_entity_type='LOCATION',target_entity_id=loc,relationship_type='visits');s.add_all([event,rel]);s.flush();event_id,rel_id=event.id,rel.id
  for record_id in (char,loc,obj,event_id,rel_id):
   approved=c.post(f'/api/v1/extraction-records/{record_id}/approve');assert approved.status_code==200,approved.text;assert approved.json()['status']=='approved'
   assert c.post(f'/api/v1/extraction-records/{record_id}/approve').json()['status']=='already_approved'
  assert [x['approval_status'] for x in c.get(f'/api/v1/projects/{pid}/characters').json()]==['APPROVED']
  assert c.get(f'/api/v1/projects/{pid}/relationships').json()[0]['approval_status']=='APPROVED'
  assert c.post(f'/api/v1/extraction-records/{obj}/reject',json={'rejection_reason':'not needed'}).status_code==200
  assert c.post(f'/api/v1/extraction-records/{rel_id}/reject',json={'rejection_reason':'not needed'}).status_code==200

def test_delete_extraction_record_removes_its_links_and_keeps_other_records():
 with TestClient(app) as c:
  pid=c.post('/api/v1/projects',json={'project_name':'Delete records','production_type':'STORY_FILM'}).json()['id']
  create=lambda kind,payload:c.post(f'/api/v1/projects/{pid}/{kind}',json=payload).json()['id']
  asha=create('characters',{'name':'Asha','category':'protagonist','attributes':{},'source_refs':[]});ravi=create('characters',{'name':'Ravi','category':'mentor','attributes':{},'source_refs':[]})
  market=create('locations',{'name':'Market','category':'place','description':'A market','attributes':{},'source_refs':[]});harbor=create('locations',{'name':'Harbor','category':'place','description':'A harbor','attributes':{},'source_refs':[]});lantern=create('objects',{'name':'Lantern','category':'prop','description':'A lantern','attributes':{},'source_refs':[]})
  link=lambda source,target:ci.AssetRelationship(project_id=pid,source_entity_type='CHARACTER',source_entity_id=source,target_entity_type='LOCATION',target_entity_id=target,relationship_type='visits')
  with ci.Session.begin() as s:
   event=ci.NarrativeEvent(project_id=pid,sequence_number=1,title='At the market',description='Asha visits the market',location_id=market);rel=link(asha,market);rel2=link(ravi,harbor);s.add_all([event,rel,rel2]);s.flush();event_id,rel_id,rel2_id=event.id,rel.id,rel2.id
  asset_names=lambda:[a['name'] for a in c.get(f'/api/v1/projects/{pid}/assets').json()]
  assert 'Asha' in asset_names()
  gone=c.delete(f'/api/v1/extraction-records/{market}')
  assert gone.status_code==200,gone.text
  assert gone.json()['removed']['relationships']==1
  assert [x['name'] for x in c.get(f'/api/v1/projects/{pid}/locations').json()]==['Harbor'] and [x['id'] for x in c.get(f'/api/v1/projects/{pid}/relationships').json()]==[rel2_id]
  assert [x['name'] for x in c.get(f'/api/v1/projects/{pid}/characters').json()]==['Asha','Ravi']
  assert c.get(f'/api/v1/projects/{pid}/events').json()[0]['location_id'] is None
  assert c.delete(f'/api/v1/extraction-records/{event_id}').status_code==200 and c.get(f'/api/v1/projects/{pid}/events').json()==[]
  assert c.delete(f'/api/v1/extraction-records/{rel2_id}').status_code==200 and c.get(f'/api/v1/projects/{pid}/relationships').json()==[] and [x['name'] for x in c.get(f'/api/v1/projects/{pid}/locations').json()]==['Harbor']
  assert c.delete(f'/api/v1/extraction-records/{asha}').status_code==200
  assert [x['name'] for x in c.get(f'/api/v1/projects/{pid}/characters').json()]==['Ravi'] and 'Asha' not in asset_names() and 'Lantern' in asset_names()
  assert c.delete('/api/v1/extraction-records/no-such-record').status_code==404

def test_edit_saves_character_type_and_events_are_listed_with_a_title():
 with TestClient(app) as c:
  pid=c.post('/api/v1/projects',json={'project_name':'Edit records','production_type':'STORY_FILM'}).json()['id']
  cid=c.post(f'/api/v1/projects/{pid}/characters',json={'name':'Asha','category':'detective','attributes':{},'source_refs':[]}).json()['id']
  c.post(f'/api/v1/projects/{pid}/events',json={'sequence_number':1,'title':'The arrival','description':'Asha arrives'})
  saved=c.put(f'/api/v1/characters/{cid}',json={'name':'Asha the detective','character_type':'protagonist','narrative_role':'hero'})
  assert saved.status_code==200,saved.text
  char=c.get(f'/api/v1/projects/{pid}/characters').json()[0]
  assert (char['name'],char['character_type'],char['narrative_role'])==('Asha the detective','protagonist','hero')
  assert c.get(f'/api/v1/projects/{pid}/events').json()[0]['title']=='The arrival'

