"""Split the challenge discussion page toggle

Revision ID: 2f6d4a9b8c31
Revises: 71e13c6b2b4a
Create Date: 2026-12-15 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "2f6d4a9b8c31"
down_revision = "71e13c6b2b4a"
branch_labels = None
depends_on = None


PAGE_COLUMNS = (
    "general_discussion_enabled",
    "post_solve_discussion_enabled",
    "writeup_enabled",
)


def upgrade():
    for column in PAGE_COLUMNS:
        op.add_column(
            "challenges",
            sa.Column(
                column,
                sa.Boolean(),
                server_default=sa.true(),
                nullable=False,
            ),
        )

    # Preserve the behavior selected through the previous all-pages toggle.
    op.execute(
        "UPDATE challenges SET "
        "general_discussion_enabled = discussion_enabled, "
        "post_solve_discussion_enabled = discussion_enabled, "
        "writeup_enabled = discussion_enabled"
    )


def downgrade():
    for column in reversed(PAGE_COLUMNS):
        op.drop_column("challenges", column)
