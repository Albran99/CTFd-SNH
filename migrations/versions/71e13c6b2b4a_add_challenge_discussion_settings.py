"""Add per-challenge discussion and writeup settings

Revision ID: 71e13c6b2b4a
Revises: 336b8c601b94
Create Date: 2026-12-15 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "71e13c6b2b4a"
down_revision = "336b8c601b94"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "challenges",
        sa.Column(
            "discussion_enabled",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )
    op.add_column(
        "challenges", sa.Column("writeup_deadline", sa.DateTime(), nullable=True)
    )


def downgrade():
    op.drop_column("challenges", "writeup_deadline")
    op.drop_column("challenges", "discussion_enabled")
