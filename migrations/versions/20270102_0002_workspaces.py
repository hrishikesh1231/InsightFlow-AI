"""Create workspace and dataset membership tables."""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "20270102_0002"
down_revision: Union[str, None] = "20261230_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "workspace_datasets",
        sa.Column("workspace_id", sa.String(length=32), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("dataset_id", sa.String(length=32), primary_key=True),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workspace_datasets_dataset_id", "workspace_datasets", ["dataset_id"])


def downgrade() -> None:
    op.drop_index("ix_workspace_datasets_dataset_id", table_name="workspace_datasets")
    op.drop_table("workspace_datasets")
    op.drop_table("workspaces")
