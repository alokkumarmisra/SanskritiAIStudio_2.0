from app import creative_intelligence as ci

def test_context_overflow_splits_source_into_smaller_sections(monkeypatch):
 def fake(text,model,project,prod,source):
  if len(text)>1200:raise ci.ContextOverflow('context length exceeded')
  return ci.AnalysisOut(language='English',summary=text),'{"summary":"ok"}'
 monkeypatch.setattr(ci,'analyze_chunk',fake)
 out=ci.analyze_resilient('x'*3000,'model','project','CREATIVE','source')
 assert len(out)>1 and ''.join(x[0] for x in out)=='x'*3000
