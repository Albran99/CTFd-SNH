"""Add writeup deadline controls and privacy

Revision ID: 8c41d7e2a590
Revises: 2f6d4a9b8c31
Create Date: 2026-12-15 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "8c41d7e2a590"
down_revision = "2f6d4a9b8c31"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "challenges",
        sa.Column(
            "writeup_deadline_enabled",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "challenges",
        sa.Column(
            "writeup_deadline_timezone",
            sa.String(length=64),
            server_default="Europe/Rome",
            nullable=False,
        ),
    )
    op.add_column(
        "challenges",
        sa.Column(
            "writeup_private",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )

    # Existing configured deadlines remain active after the switch is introduced.
    op.execute(
        "UPDATE challenges SET writeup_deadline_enabled = TRUE "
        "WHERE writeup_deadline IS NOT NULL"
    )


def downgrade():
    op.drop_column("challenges", "writeup_private")
    op.drop_column("challenges", "writeup_deadline_timezone")
    op.drop_column("challenges", "writeup_deadline_enabled")
