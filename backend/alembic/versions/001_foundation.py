"""Create historical research storage."""

from alembic import op
import sqlalchemy as sa

revision = "001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users", sa.Column("email", sa.String(254), primary_key=True),
                    sa.Column("password", sa.String(512), nullable=False))
    op.create_table("datasets", sa.Column("id", sa.String(64), primary_key=True),
                    sa.Column("owner", sa.String(254), nullable=False),
                    sa.Column("source", sa.String(100), nullable=False),
                    sa.Column("quality", sa.JSON(), nullable=False))
    op.create_index("ix_datasets_owner", "datasets", ["owner"])
    op.create_table("observations",
                    sa.Column("dataset_id", sa.String(64), sa.ForeignKey("datasets.id", ondelete="CASCADE"),
                              primary_key=True),
                    sa.Column("timestamp", sa.DateTime(timezone=True), primary_key=True),
                    sa.Column("field", sa.String(30), primary_key=True),
                    sa.Column("value", sa.Float(), nullable=False))
    op.create_table("runs", sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("owner", sa.String(254), nullable=False),
                    sa.Column("dataset_id", sa.String(64), sa.ForeignKey("datasets.id"), nullable=False),
                    sa.Column("kind", sa.String(30), nullable=False),
                    sa.Column("state", sa.String(20), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("payload", sa.JSON(), nullable=False))
    op.create_index("ix_runs_owner_kind", "runs", ["owner", "kind"])
    op.create_table("documents", sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("owner", sa.String(254), nullable=False),
                    sa.Column("title", sa.String(180), nullable=False),
                    sa.Column("source", sa.String(1000), nullable=False),
                    sa.Column("body", sa.String(), nullable=False))
    op.create_index("ix_documents_owner", "documents", ["owner"])


def downgrade():
    for table in ("documents", "runs", "observations", "datasets", "users"):
        op.drop_table(table)
