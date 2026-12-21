from fastapi.testclient import TestClient
from app.main import app
from app import creative_intelligence as ci

def test_hindi_and_multilingual_analysis_preserves_source(monkeypatch):
 with TestClient(app) as c:
  p=c.post('/api/v1/projects',json={'project_name':'Hindi AI check','production_type':'DOCUMENTARY'}).json();pid=p['id']
  samples=[('Hindi','एक युवा इंजीनियर शहर की समस्या की जाँच करती है।','Hindi','एक युवा इंजीनियर शहर की समस्या की जाँच करती है।'),('Mixed','नमस्ते, the city is changing rapidly.','Hindi-English','नमस्ते, the city is changing rapidly.')]
  for title,story,language,summary in samples:
   source=c.post(f'/api/v1/projects/{pid}/sources/text',json={'title':title,'content':story}).json();c.post(f"/api/v1/sources/{source['id']}/extract")
   result=ci.AnalysisOut(language=language,summary=summary,content_classification='story',main_subject='')
   monkeypatch.setattr(ci,'available_models',lambda:['local-test-model'])
   monkeypatch.setattr(ci,'analyze_chunk',lambda *args,r=result:(r,r.model_dump_json()))
   monkeypatch.setattr(ci,'extract_relationships',lambda *args:0)
   analyzed=c.post(f'/api/v1/projects/{pid}/analysis',json={'source_ids':[source['id']]})
   assert analyzed.status_code==200 and analyzed.json()['summary']['language']==language
   assert analyzed.json()['summary']['summary']==story
