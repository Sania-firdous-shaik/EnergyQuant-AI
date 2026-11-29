"""Persist private assistant conversation turns."""

from alembic import op
import sqlalchemy as sa

revision = "002_conversations"
down_revision = "001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("conversation_turns",
                    sa.Column("id", sa.String(36), primary_key=True),
                    sa.Column("owner", sa.String(254), sa.ForeignKey("users.email", ondelete="CASCADE"), nullable=False),
                    sa.Column("dataset_id", sa.String(64), sa.ForeignKey("datasets.id"), nullable=False),
                    sa.Column("question", sa.String(1000), nullable=False),
                    sa.Column("response", sa.JSON(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_conversation_owner_created", "conversation_turns", ["owner", "created_at"])


def downgrade():
    op.drop_table("conversation_turns")
