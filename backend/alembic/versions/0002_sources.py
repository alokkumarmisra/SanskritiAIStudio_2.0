"""Phase 2 source intake and extraction"""
from alembic import op
from app.source_intake import SourceExtraction, SourceFile
revision='0002_sources'; down_revision='0001_initial'; branch_labels=None; depends_on=None
def upgrade():
 bind=op.get_bind(); SourceFile.__table__.create(bind=bind,checkfirst=True); SourceExtraction.__table__.create(bind=bind,checkfirst=True)
def downgrade():
 bind=op.get_bind(); SourceExtraction.__table__.drop(bind=bind,checkfirst=True); SourceFile.__table__.drop(bind=bind,checkfirst=True)
