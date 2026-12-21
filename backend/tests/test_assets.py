from fastapi.testclient import TestClient
from app.main import app

def test_asset_filter_archive_review_and_version_history():
 with TestClient(app) as c:
  p=c.post('/api/v1/projects',json={'project_name':'Asset tests','production_type':'CREATIVE'}).json();pid=p['id']
  asset=c.post(f'/api/v1/projects/{pid}/assets',json={'name':'Copper key','category':'PROP','description':'An old key'}).json()
  assert c.get(f'/api/v1/projects/{pid}/assets?entity_type=OTHER').json()[0]['name']=='Copper key'
  edited=c.put(f"/api/v1/assets/{asset['id']}",json={'name':'Brass key','approval_status':'APPROVED'})
  assert edited.status_code==200 and edited.json()['version']==2
  versions=c.get(f"/api/v1/assets/{asset['id']}/versions").json()
  assert len(versions)==1 and versions[0]['payload']['name']=='Copper key'
  c.put(f"/api/v1/assets/{asset['id']}",json={'archived':True})
  assert c.get(f'/api/v1/projects/{pid}/assets').json()==[]
  assert c.get(f'/api/v1/projects/{pid}/assets?include_archived=true').json()[0]['name']=='Brass key'
