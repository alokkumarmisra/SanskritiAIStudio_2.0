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

