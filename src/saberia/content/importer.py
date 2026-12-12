
"""Importación transaccional de paquetes JSON a MariaDB."""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from saberia.content.package_loader import load_package
from saberia.persistence.database import session_scope
from saberia.persistence.repositories.academic_repository import (
    AcademicRepository,
)
from saberia.persistence.repositories.package_repository import (
    PackageRepository,
)
from saberia.persistence.repositories.question_repository import (
    QuestionRepository,
)


@dataclass(frozen=True)
class ImportResult:
    """Resultado de una importación de preguntas."""

    package_id: int
    package_uid: str
    version: str
    imported: bool
    questions_imported: int
    question_ids: tuple[int, ...]


def _calculate_hash(data: Mapping[str, Any]) -> str:
    """Calcula un SHA-256 estable para el contenido JSON."""

    canonical_content = json.dumps(
        data,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(canonical_content).hexdigest()


def _import_taxonomy(
    session: Session,
    taxonomy: Mapping[str, Any],
) -> dict[tuple[str, str, str], int]:
    """Registra o reutiliza la taxonomía y devuelve los IDs de competencias."""

    competency_ids: dict[tuple[str, str, str], int] = {}

    for category_data in taxonomy["categories"]:
        category = AcademicRepository.get_or_create_category(
            session,
            category_data["code"],
            category_data["name"],
        )

        for topic_data in category_data["topics"]:
            topic = AcademicRepository.get_or_create_topic(
                session,
                category.id,
                topic_data["code"],
                topic_data["name"],
                topic_data.get("description"),
            )

            for competency_data in topic_data["competencies"]:
                competency = AcademicRepository.get_or_create_competency(
                    session,
                    topic.id,
                    competency_data["code"],
                    competency_data["name"],
                    competency_data.get("description"),
                )

                key = (
                    category_data["code"],
                    topic_data["code"],
                    competency_data["code"],
                )
                competency_ids[key] = competency.id

    return competency_ids


def import_package(
    path: str | Path,
    session_factory: Any,
) -> ImportResult:
    """Valida e importa un paquete JSON en una única transacción.

    Si el paquete y su versión ya existen con el mismo contenido,
    devuelve un resultado sin duplicar preguntas.

    Si ocurre cualquier error durante la importación, session_scope
    revierte todos los cambios.
    """

    data = load_package(path)

    package_data = data["package"]
    source_data = data["source"]
    taxonomy_data = data["taxonomy"]

    package_uid = package_data["package_uid"]
    package_version = package_data["version"]

    package_hash = _calculate_hash(data)

    question_ids: list[int] = []

    with session_scope(session_factory) as session:
        source = PackageRepository.get_or_create_source(
            session,
            name=source_data["name"],
            license_code=source_data["license_code"],
            license_url=source_data.get("license_url"),
            attribution_text=source_data.get("attribution_text"),
            url=source_data.get("url"),
        )

        package, created = PackageRepository.get_or_create_package(
            session,
            package_uid=package_uid,
            name=package_data["name"],
            version=package_version,
            source_id=source.id,
            checksum_sha256=package_hash,
        )

        if not created:
            return ImportResult(
                package_id=package.id,
                package_uid=package_uid,
                version=package_version,
                imported=False,
                questions_imported=0,
                question_ids=(),
            )

        competency_ids = _import_taxonomy(
            session,
            taxonomy_data,
        )

        for question_data in data["questions"]:
            competency_key = (
                question_data["category_code"],
                question_data["topic_code"],
                question_data["competency_code"],
            )

            competency_id = competency_ids[competency_key]

            question_hash = _calculate_hash(question_data)

            question = QuestionRepository.create_question(
                session,
                package_id=package.id,
                competency_id=competency_id,
                external_id=question_data["external_id"],
                language=question_data["language"],
                qtype=question_data["qtype"],
                prompt=question_data["prompt"],
                explanation=question_data["explanation"],
                age_min=question_data["age_min"],
                age_max=question_data["age_max"],
                difficulty=question_data["difficulty"],
                origin=question_data["origin"],
                content_hash=question_hash,
                options=question_data["options"],
                media_path=question_data.get("media_path"),
            )

            question_ids.append(question.id)

        result = ImportResult(
            package_id=package.id,
            package_uid=package_uid,
            version=package_version,
            imported=True,
            questions_imported=len(question_ids),
            question_ids=tuple(question_ids),
        )

    return result
