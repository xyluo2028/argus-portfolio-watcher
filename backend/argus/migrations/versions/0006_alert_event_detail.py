"""alert_event.detail: the close and moving average a close_below_sma / close_above_sma alert compared (B-170)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Idempotent like the baseline: a database created by create_all already has it.
    if 'detail' in {c['name'] for c in sa.inspect(op.get_bind()).get_columns('alert_event')}:
        return
    with op.batch_alter_table('alert_event') as b:
        b.add_column(sa.Column('detail', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('alert_event') as b:
        b.drop_column('detail')
