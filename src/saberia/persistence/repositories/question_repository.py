
"""Repositorio de preguntas y opciones."""

from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from saberia.persistence.models.questions import Question, QuestionOption


class QuestionRepository:
    """Gestiona preguntas y sus opciones de respuesta."""

    @staticmethod
    def get_by_external_id(
        session: Session,
        package_id: int,
        external_id: str,
    ) -> Question | None:
        return session.scalar(
            select(Question).where(
                Question.package_id == package_id,
                Question.external_id == external_id,
            )
        )

    @staticmethod
    def create_question(
        session: Session,
        *,
        package_id: int,
        competency_id: int,
        external_id: str,
        language: str,
        qtype: str,
        prompt: str,
        explanation: str,
        age_min: int,
        age_max: int | None,
        difficulty: int,
        origin: str,
        content_hash: str,
        options: Sequence[Mapping[str, object]],
        media_path: str | None = None,
    ) -> Question:
        existing = QuestionRepository.get_by_external_id(
            session,
            package_id,
            external_id,
        )

        if existing is not None:
            raise ValueError(
                f"La pregunta '{external_id}' ya existe en este paquete."
            )

        question = Question(
            package_id=package_id,
            competency_id=competency_id,
            external_id=external_id,
            language=language,
            qtype=qtype,
            prompt=prompt,
            explanation=explanation,
            age_min=age_min,
            age_max=age_max,
            difficulty=difficulty,
            origin=origin,
            content_hash=content_hash,
            media_path=media_path,
            status="draft",
        )

        session.add(question)
        session.flush()

        for position, option_data in enumerate(options, start=1):
            option = QuestionOption(
                question_id=question.id,
                position=position,
                text=str(option_data["text"]),
                is_correct=bool(option_data["is_correct"]),
            )
            session.add(option)

        session.flush()
        return question

    @staticmethod
    def publish_question(
        session: Session,
        question_id: int,
    ) -> Question:
        """Publica una pregunta mediante una acción manual explícita."""

        question = session.scalar(
            select(Question)
            .options(selectinload(Question.options))
            .where(Question.id == question_id)
        )

        if question is None:
            raise ValueError("La pregunta solicitada no existe.")

        if question.status == "published":
            return question

        if question.status == "retired":
            raise ValueError(
                "No se puede publicar una pregunta retirada."
            )

        if not question.explanation or not question.explanation.strip():
            raise ValueError(
                "La pregunta necesita una explicación antes de publicarse."
            )

        if not question.options:
            raise ValueError(
                "La pregunta necesita opciones antes de publicarse."
            )

        correct_options = [
            option for option in question.options if option.is_correct
        ]

        if len(correct_options) != 1:
            raise ValueError(
                "La pregunta debe tener exactamente una opción correcta."
            )

        question.status = "published"
        session.flush()

        return question
