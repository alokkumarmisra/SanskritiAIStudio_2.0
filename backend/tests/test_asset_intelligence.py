from fastapi.testclient import TestClient
from app.main import app
from pathlib import Path
import json


def _mk_png(path: Path, w=64, h=64):
    # minimal valid PNG
    import zlib, struct
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        return c
    raw = b''.join(b'\x00' + b'\xff\x00\x00' * w for _ in range(h))
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_asset_spec_sync_and_overview():
    with TestClient(app) as c:
        p = c.post('/api/v1/projects', json={'project_name':'A4','production_type':'CREATIVE'}).json(); pid=p['id']
        # create canonical entities
        c.post(f'/api/v1/projects/{pid}/characters', json={'name':'Hero','category':'lead','description':'brave hero','attributes':{'hair':'black'}})
        c.post(f'/api/v1/projects/{pid}/locations', json={'name':'Fort','category':'exterior','description':'ancient fort'})
        c.post(f'/api/v1/projects/{pid}/objects', json={'name':'Sword','category':'weapon','description':'silver sword'})
        r = c.post(f'/api/v1/projects/{pid}/asset-specs/sync')
        assert r.status_code == 200
        body = r.json()
        assert body['spec_count'] == 3
        specs = c.get(f'/api/v1/projects/{pid}/asset-specs').json()
        assert len(specs) == 3
        types = sorted([s['canonical_entity_type'] for s in specs])
        assert types == ['CHARACTER','LOCATION','OBJECT']
        # no duplicates on second sync
        r2 = c.post(f'/api/v1/projects/{pid}/asset-specs/sync')
        assert r2.status_code == 200
        specs2 = c.get(f'/api/v1/projects/{pid}/asset-specs').json()
        assert len(specs2) == 3
        ov = c.get(f'/api/v1/projects/{pid}/asset-studio/overview').json()
        assert ov['total_specs'] == 3
        assert ov['missing_master_count'] == 3


def test_style_bible_crud():
    with TestClient(app) as c:
        p = c.post('/api/v1/projects', json={'project_name':'A4 style','production_type':'CREATIVE'}).json(); pid=p['id']
        r = c.put(f'/api/v1/projects/{pid}/style-bible', json={'name':'My Style','visual_genre':'fantasy','rendering_style':'cinematic','color_palette':['gold','indigo']})
        assert r.status_code == 200
        b = r.json()
        assert b['name'] == 'My Style'
        assert b['color_palette'] == ['gold','indigo']
        g = c.get(f'/api/v1/projects/{pid}/style-bible').json()
        assert g['visual_genre'] == 'fantasy'
        ap = c.post(f'/api/v1/projects/{pid}/style-bible/approve')
        assert ap.status_code == 200
        assert ap.json()['approval_status'] == 'APPROVED'


def test_generation_job_and_review_flow(monkeypatch, tmp_path):
    # Mock ComfyUI adapter
    from app import asset_intelligence as ai
    class FakeAdapter:
        base_url = 'http://fake'
        def __init__(self, *a, **k): pass
        def health(self): return {'available': True}
        def load_workflow(self, workflow): return {'1': {'class_type':'KSampler','inputs':{'seed':1,'steps':1,'cfg':1,'sampler_name':'euler','scheduler':'normal','denoise':1}}, '2': {'class_type':'CLIPTextEncode','inputs':{'text':'x'},'_meta':{'title':'Positive'}}, '3': {'class_type':'CLIPTextEncode','inputs':{'text':'y'},'_meta':{'title':'Negative'}}, '4': {'class_type':'SaveImage','inputs':{'filename_prefix':'test'}}}
        def apply_settings(self, graph, **kw): return graph
        def upload_image(self, path): return {'name': path.name}
        def submit_prompt(self, graph, client_id=None): return 'prompt-123'
        def history(self, prompt_id): return {prompt_id: {'status': {'completed': True, 'status_str': 'success'}, 'outputs': {'4': {'images': [{'filename':'out.png','subfolder':'','type':'output'}]}}}}
        def queue(self): return {'queue_running': [], 'queue_pending': []}
        def download_view(self, filename, subfolder='', folder_type='output'):
            # return a real png
            p = tmp_path / 'out.png'
            _mk_png(p)
            return p.read_bytes()
        def interrupt(self): pass

    monkeypatch.setattr(ai, 'ComfyUIAdapter', FakeAdapter)
    # run worker synchronously by calling internal runner
    monkeypatch.setattr(ai, '_ensure_worker', lambda: None)

    with TestClient(app) as c:
        p = c.post('/api/v1/projects', json={'project_name':'A4 gen','production_type':'CREATIVE'}).json(); pid=p['id']
        ch = c.post(f'/api/v1/projects/{pid}/characters', json={'name':'Hero','category':'lead','description':'brave hero','attributes':{}}).json()
        c.post(f'/api/v1/projects/{pid}/asset-specs/sync')
        specs = c.get(f'/api/v1/projects/{pid}/asset-specs').json()
        spec = specs[0]
        # create job
        jr = c.post(f'/api/v1/projects/{pid}/asset-generation-jobs', json={'spec_id': spec['id'], 'asset_category':'character','asset_type':'master','prompt':'hero portrait','workflow':'test.json','generation_settings':{'width':64,'height':64}})
        assert jr.status_code == 200
        job = jr.json()['job']
        assert job['status'] in ('QUEUED','PENDING')
        # run it synchronously
        ai._run_generation_job(job['id'])
        job2 = c.get(f"/api/v1/asset-generation-jobs/{job['id']}").json()
        assert job2['status'] == 'COMPLETED'
        assert len(job2['output_image_ids']) == 1
        # list images
        imgs = c.get(f'/api/v1/projects/{pid}/asset-images').json()
        assert len(imgs) >= 1
        img = imgs[0]
        assert img['approval_status'] == 'NEEDS_REVIEW'
        assert img['file_path']
        # quality checks exist
        checks = c.get(f"/api/v1/asset-images/{img['id']}/quality-checks").json()
        names = [x['check_name'] for x in checks]
        assert 'file_exists' in names
        assert 'file_format' in names
        # approve
        ar = c.post(f"/api/v1/asset-images/{img['id']}/approve", json={'status':'APPROVED','set_as_master':True})
        assert ar.status_code == 200
        approved = ar.json()
        assert approved['approval_status'] == 'APPROVED'
        assert approved['is_master'] is True
        # spec master updated
        spec2 = c.get(f"/api/v1/asset-specs/{spec['id']}").json()
        assert spec2['master_image_id'] == img['id']


def test_approval_blocks_missing_file():
    with TestClient(app) as c:
        p = c.post('/api/v1/projects', json={'project_name':'A4 bad','production_type':'CREATIVE'}).json(); pid=p['id']
        # insert image record pointing to missing file via DB
        from app.asset_intelligence import AssetImage, AssetQualityCheck, Session as S
        with S.begin() as s:
            img = AssetImage(project_id=pid, canonical_entity_type='CHARACTER', canonical_entity_id='x', asset_category='character', asset_type='master', name='bad', file_path='C:/nope/missing.png', file_format='png')
            s.add(img); s.flush()
            s.add(AssetQualityCheck(project_id=pid, asset_image_id=img.id, check_name='file_exists', status='FAILED', severity='error', message='missing'))
            iid = img.id
        r = c.post(f'/api/v1/asset-images/{iid}/approve', json={'status':'APPROVED'})
        assert r.status_code == 409
