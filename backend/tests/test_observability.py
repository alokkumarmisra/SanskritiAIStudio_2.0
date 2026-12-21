from fastapi.testclient import TestClient
from app.main import app
from app.observability import AIObservabilityService, redact_sensitive

def test_execution_lifecycle_and_ordered_event_replay():
    eid=AIObservabilityService.create_execution(None,'TEST','lm_studio','local-test','test-flow')
    AIObservabilityService.stage(eid,'request','Request','RUNNING')
    AIObservabilityService.event(eid,'response.delta',{'text':'part'})
    AIObservabilityService.stage(eid,'request','Request','COMPLETED')
    AIObservabilityService.status(eid,'COMPLETED','Done')
    with TestClient(app) as client:
        detail=client.get(f'/api/v1/observability/executions/{eid}')
        events=client.get(f'/api/v1/observability/executions/{eid}/events')
    assert detail.status_code==200 and detail.json()['status']=='COMPLETED'
    assert [x['sequence_number'] for x in events.json()]==sorted(x['sequence_number'] for x in events.json())
    assert any(x['event_type']=='job.completed' for x in events.json())
    assert any(x['stage_name']=='Request' and x['status']=='COMPLETED' for x in detail.json()['stages'])

def test_response_stream_is_not_persisted_by_default_and_redaction():
    eid=AIObservabilityService.create_execution(None,'TEST','lm_studio','local-test')
    AIObservabilityService.event(eid,'response.delta',{'text':'private generated text','chunk_characters':22})
    with TestClient(app) as client:
        events=client.get(f'/api/v1/observability/executions/{eid}/events').json()
    delta=next(x for x in events if x['event_type']=='response.delta')
    assert 'text' not in delta['payload']
    assert redact_sensitive('api_key=secret123 Bearer abcd1234')=='api_key=[REDACTED] Bearer [REDACTED]'

def test_settings_reject_unknown_keys():
    with TestClient(app) as client:
        response=client.put('/api/v1/observability/settings',json={'unknown_setting':True})
    assert response.status_code==422
