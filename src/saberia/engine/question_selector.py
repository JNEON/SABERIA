"""Selector de preguntas para las partidas de SABERIA."""

import random

from sqlalchemy.orm import Session

from saberia.domain.entities import Question, QuestionOption
from saberia.domain.enums import Difficulty, QuestionType
from saberia.persistence.repositories.question_repository import (
    QuestionRepository,
)


class QuestionSelector:
    """Selecciona preguntas compatibles con el participante."""

    @staticmethod
    def select_question(
        session: Session,
        *,
        age: int,
        language: str = "es",
        category_code: str | None = None,
        difficulty: Difficulty | None = None,
        excluded_question_ids: set[str] | None = None,
        rng: random.Random | None = None,
    ) -> Question | None:
        """Selecciona una pregunta publicada y la convierte al dominio."""

        excluded_ids = excluded_question_ids or set()
        generator = rng or random.Random()

        candidates = QuestionRepository.list_available(
            session,
            age=age,
            language=language,
            category_code=category_code,
            difficulty=difficulty.value if difficulty else None,
            excluded_question_ids=tuple(
                int(question_id) for question_id in excluded_ids
            ),
            limit=25,
            randomize=True,
            rng=generator,
        )

        if not candidates:
            return None

        selected = generator.choice(candidates)

        options = tuple(
            QuestionOption(
                option_id=str(option.id),
                text=option.text,
            )
            for option in sorted(
                selected.options,
                key=lambda option: option.position,
            )
        )

        correct_option = next(
            option for option in selected.options if option.is_correct
        )

        return Question(
            question_id=str(selected.id),
            statement=selected.prompt,
            competency_id=str(selected.competency_id),
            age_min=selected.age_min,
            age_max=selected.age_max,
            difficulty=Difficulty(selected.difficulty),
            question_type=QuestionType(selected.qtype),
            options=options,
            correct_option_id=str(correct_option.id),
            explanation=selected.explanation or "",
            source=selected.package.source.name,
            language=selected.language,
        )