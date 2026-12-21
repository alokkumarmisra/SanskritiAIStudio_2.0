from fastapi.testclient import TestClient
from app.main import app

def test_hindi_and_multilingual_sources_preserve_original_text():
 with TestClient(app) as c:
  p=c.post('/api/v1/projects',json={'project_name':'Hindi source','production_type':'DOCUMENTARY'}).json();pid=p['id']
  hindi='एक युवा इंजीनियर शहर की समस्या की जाँच करती है।'
  source=c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Hindi','content':hindi}).json()
  extracted=c.post(f"/api/v1/sources/{source['id']}/extract").json()
  assert extracted['text']==hindi
  mixed='नमस्ते, the city is changing rapidly.'
  source2=c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':'Mixed','content':mixed}).json()
  assert c.post(f"/api/v1/sources/{source2['id']}/extract").json()['text']==mixed
