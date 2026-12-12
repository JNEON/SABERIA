"""Add round number to game turns.

Revision ID: b6e31a9c42d7
Revises: a14c9e62b731
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "b6e31a9c42d7"
down_revision = "a14c9e62b731"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Añade el número de ronda a cada turno histórico."""
    op.add_column(
        "game_turns",
        sa.Column(
            "round_no",
            mysql.SMALLINT(unsigned=True),
            nullable=False,
            server_default="1",
        ),
    )
    op.create_index(
        "ix_game_turns_game_round",
        "game_turns",
        ["game_id", "round_no"],
        unique=False,
    )
    op.alter_column(
        "game_turns",
        "round_no",
        server_default=None,
        existing_type=mysql.SMALLINT(unsigned=True),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Retira el número de ronda y su índice."""
    op.drop_index("ix_game_turns_game_round", table_name="game_turns")
    op.drop_column("game_turns", "round_no")
