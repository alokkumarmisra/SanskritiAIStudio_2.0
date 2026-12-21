"""Asset history snapshots"""
from alembic import op
from app.creative_intelligence import AssetVersion
revision='0007_asset_versions'; down_revision='0006_event_entities'; branch_labels=None; depends_on=None
def upgrade():AssetVersion.__table__.create(bind=op.get_bind(),checkfirst=True)
def downgrade():AssetVersion.__table__.drop(bind=op.get_bind(),checkfirst=True)
