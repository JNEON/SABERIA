"""Repositorio de preguntas y opciones."""

import random
from collections.abc import Mapping, Sequence

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from saberia.persistence.models.academic import (
    Category,
    Competency,
    Topic,
)
from saberia.persistence.models.questions import (
    Question,
    QuestionOption,
    QuestionPackage,
)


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

    @staticmethod
    def list_published_categories(
        session: Session,
        *,
        language: str = "es",
    ) -> list[Category]:
        """Devuelve categorías ordenadas que tienen al menos una pregunta publicada."""
        statement = (
            select(Category)
            .join(Category.topics)
            .join(Topic.competencies)
            .join(Competency.questions)
            .where(
                Question.status == "published",
                Question.language == language,
            )
            .distinct()
            .order_by(Category.sort_order, Category.name)
        )
        return list(session.scalars(statement).all())

    @staticmethod
    def list_available(
        session: Session,
        *,
        age: int,
        language: str = "es",
        category_code: str | None = None,
        difficulty: int | None = None,
        excluded_question_ids: tuple[int, ...] = (),
        limit: int = 100,
        randomize: bool = False,
        rng: random.Random | None = None,
    ) -> list[Question]:
        """Consulta preguntas publicadas compatibles con una partida."""

        if isinstance(age, bool) or not isinstance(age, int) or age < 4:
            raise ValueError("La edad debe ser un entero igual o superior a 4.")

        if not language.strip():
            raise ValueError("El idioma es obligatorio.")

        if limit < 1:
            raise ValueError("El límite debe ser mayor que cero.")

        if difficulty is not None and difficulty not in range(1, 6):
            raise ValueError("La dificultad debe estar entre 1 y 5.")

        filters = [
            Question.status == "published",
            Question.language == language,
            Question.age_min <= age,
            or_(
                Question.age_max.is_(None),
                Question.age_max >= age,
            ),
        ]

        if category_code is not None:
            filters.append(Category.code == category_code)

        if difficulty is not None:
            filters.append(Question.difficulty == difficulty)

        if excluded_question_ids:
            filters.append(Question.id.not_in(excluded_question_ids))

        if randomize:
            id_stmt = (
                select(Question.id)
                .join(Question.competency)
                .join(Competency.topic)
                .join(Topic.category)
                .where(*filters)
            )
            candidate_ids = list(session.scalars(id_stmt).all())
            if not candidate_ids:
                return []
            generator = rng or random.Random()
            chosen_ids = (
                generator.sample(candidate_ids, k=limit)
                if len(candidate_ids) > limit
                else candidate_ids
            )
            statement = (
                select(Question)
                .options(
                    selectinload(Question.options),
                    selectinload(Question.competency)
                    .selectinload(Competency.topic)
                    .selectinload(Topic.category),
                    selectinload(Question.package)
                    .selectinload(QuestionPackage.source),
                )
                .where(Question.id.in_(chosen_ids))
            )
            questions = list(session.scalars(statement).unique().all())
            generator.shuffle(questions)
            return questions

        statement = (
            select(Question)
            .join(Question.competency)
            .join(Competency.topic)
            .join(Topic.category)
            .options(
                selectinload(Question.options),
                selectinload(Question.competency)
                .selectinload(Competency.topic)
                .selectinload(Topic.category),
                selectinload(Question.package)
                .selectinload(QuestionPackage.source),
            )
            .where(*filters)
            .order_by(Question.id)
            .limit(limit)
        )

        return list(session.scalars(statement).unique().all())