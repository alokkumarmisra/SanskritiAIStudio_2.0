"""Add project scoped aliases for canonical cross-chunk entity matching."""
from alembic import op
from app.creative_intelligence import EntityAlias
revision='0009_entity_aliases';down_revision='0008_observability';branch_labels=None;depends_on=None
def upgrade():EntityAlias.__table__.create(bind=op.get_bind(),checkfirst=True)
def downgrade():EntityAlias.__table__.drop(bind=op.get_bind(),checkfirst=True)
