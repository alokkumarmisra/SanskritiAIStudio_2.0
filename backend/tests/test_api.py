import pytest
from fastapi.testclient import TestClient
from app.main import app
@pytest.fixture
def client():
 with TestClient(app) as c: yield c
def test_health_projects_and_archive(client):
 assert client.get('/api/v1/health').json()['status']=='ok'
 p=client.post('/api/v1/projects',json={'project_name':'Acceptance','production_type':'CREATIVE'}).json()
 assert p['project_status']=='DRAFT'
 assert client.put('/api/v1/projects/'+p['id'],json={'description':'Edited'}).json()['description']=='Edited'
 assert client.delete('/api/v1/projects/'+p['id']).json()['project_status']=='ARCHIVED'
 assert client.put('/api/v1/projects/'+p['id'],json={'project_status':'DRAFT'}).json()['project_status']=='DRAFT'
def test_settings_and_jobs(client):
 assert client.put('/api/v1/settings',json={'mode':'PROFESSIONAL'}).json()['mode']=='PROFESSIONAL'
 j=client.post('/api/v1/jobs',json={'job_type':'TEST'}).json()
 assert j['status']=='PENDING'
 assert client.post('/api/v1/jobs/'+j['id']+'/cancel').json()['status']=='CANCELLED'
