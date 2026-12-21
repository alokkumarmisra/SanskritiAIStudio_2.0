"""Unified asset registry"""
from alembic import op
from app.creative_intelligence import Asset
revision='0004_assets'; down_revision='0003_creative_intelligence'; branch_labels=None; depends_on=None
def upgrade():Asset.__table__.create(bind=op.get_bind(),checkfirst=True)
def downgrade():Asset.__table__.drop(bind=op.get_bind(),checkfirst=True)
