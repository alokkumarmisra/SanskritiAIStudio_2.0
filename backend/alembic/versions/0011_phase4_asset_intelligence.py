"""Phase 4 asset intelligence tables"""
from alembic import op
from app.asset_intelligence import (
    VisualStyleBible, AssetSpecification, AssetImage, AssetGenerationJob,
    AssetQualityCheck, AssetApproval, AssetDependency,
)

revision = '0011_phase4_asset_intelligence'
down_revision = '0010_production_intelligence'
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    for cls in [VisualStyleBible, AssetSpecification, AssetImage, AssetGenerationJob, AssetQualityCheck, AssetApproval, AssetDependency]:
        cls.__table__.create(bind=bind, checkfirst=True)

def downgrade():
    bind = op.get_bind()
    for cls in [AssetDependency, AssetApproval, AssetQualityCheck, AssetGenerationJob, AssetImage, AssetSpecification, VisualStyleBible]:
        cls.__table__.drop(bind=bind, checkfirst=True)
