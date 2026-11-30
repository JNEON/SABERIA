
"""Remove mandatory in-app approval for AI-assisted questions.

Revision ID: a14c9e62b731
Revises: 7c367e79f877
"""

from alembic import op

revision = "a14c9e62b731"
down_revision = "7c367e79f877"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Permite publicar contenido AI-assisted previamente aprobado."""
    op.drop_constraint(
        op.f("ck_questions_ai_published_requires_validation"),
        "questions",
        type_="check",
    )


def downgrade() -> None:
    """Restaura la exigencia anterior de validación registrada."""
    op.create_check_constraint(
        "ck_questions_ai_published_requires_validation",
        "questions",
        """
        origin != 'ai_assisted'
        OR status != 'published'
        OR (
            validated_by IS NOT NULL
            AND validated_at IS NOT NULL
        )
        """,
    )
