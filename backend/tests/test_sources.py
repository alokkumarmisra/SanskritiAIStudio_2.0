from fastapi.testclient import TestClient
from app.main import app

def project(client):
 return client.post('/api/v1/projects',json={'project_name':'Sources test','production_type':'CREATIVE'}).json()['id']

def test_text_entry_extract_and_duplicate(client=None):
 with TestClient(app) as c:
  pid=project(c)
  story='A young engineer finds a problem in a city.\nShe investigates.'
  created=c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Sample','content':story})
  assert created.status_code==200
  sid=created.json()['id']
  extracted=c.post(f'/api/v1/sources/{sid}/extract')
  assert extracted.status_code==200
  assert extracted.json()['text']==story
  assert extracted.json()['metadata']['line_count']==2
  assert c.get(f'/api/v1/sources/{sid}/extraction').json()['status']=='COMPLETED'
  assert c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Again','content':story}).status_code==409

def test_upload_validation_and_txt_extract():
 with TestClient(app) as c:
  pid=project(c)
  bad=c.post(f'/api/v1/projects/{pid}/sources',files=[('files',('fake.pdf',b'plain text','application/pdf'))])
  assert bad.status_code==200 and bad.json()['errors']
  good=c.post(f'/api/v1/projects/{pid}/sources',files=[('files',('story.txt','Hello\nWorld'.encode(),'text/plain'))])
  assert good.status_code==200 and len(good.json()['sources'])==1
  sid=good.json()['sources'][0]['id']
  assert c.post(f'/api/v1/sources/{sid}/extract').json()['text']=='Hello\nWorld'
