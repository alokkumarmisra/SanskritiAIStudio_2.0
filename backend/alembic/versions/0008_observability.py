"""Additive AI execution and event history."""
from alembic import op
from app.observability import AIExecution, AIExecutionEvent, AIExecutionStage
revision='0008_observability';down_revision='0007_asset_versions';branch_labels=None;depends_on=None
def upgrade():
    bind=op.get_bind()
    for model in (AIExecution,AIExecutionStage,AIExecutionEvent):model.__table__.create(bind=bind,checkfirst=True)
def downgrade():
    bind=op.get_bind()
    for model in (AIExecutionEvent,AIExecutionStage,AIExecution):model.__table__.drop(bind=bind,checkfirst=True)
