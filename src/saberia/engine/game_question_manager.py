"""Gestión de preguntas durante una partida de SABERIA."""

import random

from sqlalchemy.orm import Session

from saberia.domain.entities import GameSession, Question
from saberia.domain.enums import Difficulty
from saberia.engine.question_selector import QuestionSelector


class GameQuestionManager:
    """Coordina la selección y el registro de preguntas de una partida."""

    def __init__(
        self,
        selector: QuestionSelector | None = None,
    ) -> None:
        self.selector = selector or QuestionSelector()

    def get_next_question(
        self,
        db_session: Session,
        game_session: GameSession,
        *,
        age: int,
        language: str = "es",
        category_code: str | None = None,
        difficulty: Difficulty | None = None,
        rng: random.Random | None = None,
    ) -> Question | None:
        """Obtiene y registra la siguiente pregunta de la partida."""

        if game_session.is_finished:
            raise ValueError(
                "No se pueden seleccionar preguntas de una partida finalizada."
            )

        question = self.selector.select_question(
            db_session,
            age=age,
            language=language,
            category_code=category_code,
            difficulty=difficulty,
            excluded_question_ids=game_session.asked_question_ids,
            rng=rng,
        )

        if question is None:
            return None

        game_session.register_question(question.question_id)

        return question