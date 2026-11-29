"""Add durable analysis job leases and active-job deduplication."""

from alembic import op
import sqlalchemy as sa

revision = "003_job_leases"
down_revision = "002_conversations"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("runs", sa.Column("lease_until", sa.DateTime(timezone=True)))
    op.add_column("runs", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("runs", sa.Column("active_key", sa.String(64)))
    op.create_index("ix_runs_active_key", "runs", ["active_key"], unique=True)
    op.create_index("ix_runs_state_created", "runs", ["state", "created_at"])


def downgrade():
    op.drop_index("ix_runs_state_created", table_name="runs")
    op.drop_index("ix_runs_active_key", table_name="runs")
    op.drop_column("runs", "active_key")
    op.drop_column("runs", "attempts")
    op.drop_column("runs", "lease_until")
