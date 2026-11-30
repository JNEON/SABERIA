
"""Repositorio de categorías, temas y competencias."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from saberia.persistence.models.academic import (
    Category,
    Competency,
    Topic,
)


class AcademicRepository:
    """Gestiona la taxonomía académica."""

    @staticmethod
    def get_or_create_category(
        session: Session,
        code: str,
        name: str,
    ) -> Category:
        category = session.scalar(
            select(Category).where(Category.code == code)
        )

        if category is None:
            category = Category(code=code, name=name)
            session.add(category)
            session.flush()
        elif category.name != name:
            category.name = name
            session.flush()

        return category

    @staticmethod
    def get_or_create_topic(
        session: Session,
        category_id: int,
        code: str,
        name: str,
        description: str | None = None,
    ) -> Topic:
        topic = session.scalar(
            select(Topic).where(
                Topic.category_id == category_id,
                Topic.code == code,
            )
        )

        if topic is None:
            topic = Topic(
                category_id=category_id,
                code=code,
                name=name,
                description=description,
            )
            session.add(topic)
            session.flush()
        else:
            topic.name = name
            topic.description = description
            session.flush()

        return topic

    @staticmethod
    def get_or_create_competency(
        session: Session,
        topic_id: int,
        code: str,
        name: str,
        description: str | None = None,
    ) -> Competency:
        competency = session.scalar(
            select(Competency).where(
                Competency.topic_id == topic_id,
                Competency.code == code,
            )
        )

        if competency is None:
            competency = Competency(
                topic_id=topic_id,
                code=code,
                name=name,
                description=description,
            )
            session.add(competency)
            session.flush()
        else:
            competency.name = name
            competency.description = description
            session.flush()

        return competency
