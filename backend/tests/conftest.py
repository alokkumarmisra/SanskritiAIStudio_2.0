import os
import shutil
import tempfile
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config

TEST_ROOT = Path(tempfile.mkdtemp(prefix='sanskriti-tests-'))
os.environ['SANSKRITI_DATA_ROOT'] = str(TEST_ROOT)
config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
config.set_main_option('script_location', str(Path(__file__).resolve().parents[1] / 'alembic'))
command.upgrade(config, 'head')

def pytest_sessionfinish(session, exitstatus):
    try:
        from app.main import engine
        engine.dispose()
    except Exception:
        pass
    shutil.rmtree(TEST_ROOT, ignore_errors=True)
