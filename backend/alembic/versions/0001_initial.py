"""Initial Phase 1 schema"""
from alembic import op
from app.main import Base
revision='0001_initial'; down_revision=None; branch_labels=None; depends_on=None
PHASE1=['projects','app_settings','ai_providers','generation_jobs','job_dependencies']
def upgrade():
 bind=op.get_bind()
 for name in PHASE1:Base.metadata.tables[name].create(bind=bind,checkfirst=True)
def downgrade():
 bind=op.get_bind()
 for name in reversed(PHASE1):Base.metadata.tables[name].drop(bind=bind,checkfirst=True)
