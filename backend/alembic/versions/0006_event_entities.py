"""Narrative event entity associations"""
from alembic import op
from app.creative_intelligence import EventEntity
revision='0006_event_entities'; down_revision='0005_event_versions'; branch_labels=None; depends_on=None
def upgrade():EventEntity.__table__.create(bind=op.get_bind(),checkfirst=True)
def downgrade():EventEntity.__table__.drop(bind=op.get_bind(),checkfirst=True)
