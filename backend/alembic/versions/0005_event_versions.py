"""Add narrative event version field"""
from alembic import op
from sqlalchemy import inspect
revision='0005_event_versions'; down_revision='0004_assets'; branch_labels=None; depends_on=None
def upgrade():
 c=op.get_bind()
 if 'narrative_events' in inspect(c).get_table_names() and 'version' not in {x['name'] for x in inspect(c).get_columns('narrative_events')}:
  with op.batch_alter_table('narrative_events') as b:b.add_column(__import__('sqlalchemy').Column('version',__import__('sqlalchemy').Integer(),nullable=False,server_default='1'))
def downgrade():
 c=op.get_bind()
 if 'narrative_events' in inspect(c).get_table_names() and 'version' in {x['name'] for x in inspect(c).get_columns('narrative_events')}:
  with op.batch_alter_table('narrative_events') as b:b.drop_column('version')
