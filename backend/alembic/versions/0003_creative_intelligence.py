"""Phase 2 creative intelligence, entity registry and blueprint tables"""
from alembic import op
from app.creative_intelligence import AnalysisSession, AnalysisResult, Character, CharacterAlias, Location, ObjectEntity, AssetRelationship, NarrativeEvent, CreativeBlueprint, BlueprintVersion, AnalysisFeedback, SourceReference
revision='0003_creative_intelligence'; down_revision='0002_sources'; branch_labels=None; depends_on=None
TABLES=[AnalysisSession,AnalysisResult,Character,CharacterAlias,Location,ObjectEntity,AssetRelationship,NarrativeEvent,CreativeBlueprint,BlueprintVersion,AnalysisFeedback,SourceReference]
def upgrade():
 b=op.get_bind()
 for model in TABLES:model.__table__.create(bind=b,checkfirst=True)
def downgrade():
 b=op.get_bind()
 for model in reversed(TABLES):model.__table__.drop(bind=b,checkfirst=True)
