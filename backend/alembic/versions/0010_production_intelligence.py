"""Phase 3 production intelligence tables"""
from alembic import op
from app.production_intelligence import (
    ProductionRun,
    ProductionRunStage,
    ProductionStrategy,
    NarrativeSequence,
    ProductionScene,
    ProductionShot,
    ShotPerformance,
    CinematographyDirection,
    ContinuityCheck,
    ProductionAssetRequirement,
    ProductionBlueprint,
    ProductionBlueprintVersion,
    ProductionApproval,
)

revision = '0010_production_intelligence'
down_revision = '0009_entity_aliases'
branch_labels = None
depends_on = None

TABLES = [
    ProductionBlueprint,
    ProductionBlueprintVersion,
    ProductionRun,
    ProductionRunStage,
    ProductionStrategy,
    NarrativeSequence,
    ProductionScene,
    ProductionShot,
    ShotPerformance,
    CinematographyDirection,
    ContinuityCheck,
    ProductionAssetRequirement,
    ProductionApproval,
]

def upgrade():
    b = op.get_bind()
    for model in TABLES:
        model.__table__.create(bind=b, checkfirst=True)

def downgrade():
    b = op.get_bind()
    for model in reversed(TABLES):
        model.__table__.drop(bind=b, checkfirst=True)
