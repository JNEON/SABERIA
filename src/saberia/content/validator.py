"""Validación estructural y semántica de paquetes de preguntas."""

import re
from collections.abc import Mapping
from datetime import date
from uuid import UUID

from saberia.content.schema import (
    AGE_MIN,
    DIFFICULTY_MAX,
    DIFFICULTY_MIN,
    EDITORIAL_REVIEW_STATUSES,
    FIELD_LIMITS,
    QUESTION_ORIGINS,
    QUESTION_TYPES,
    SUPPORTED_SCHEMA_VERSIONS,
)

VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")

PACKAGE_KEYS = {"schema_version", "package", "source", "taxonomy", "questions"}
PACKAGE_METADATA_KEYS = {"package_uid", "name", "version"}
SOURCE_KEYS = {"name", "license_code", "license_url", "attribution_text", "url"}
TAXONOMY_KEYS = {"categories"}
CATEGORY_KEYS = {"code", "name", "topics"}
TOPIC_KEYS = {"code", "name", "competencies", "description"}
COMPETENCY_KEYS = {"code", "name", "description"}
QUESTION_KEYS = {
    "external_id", "category_code", "topic_code", "competency_code",
    "language", "qtype", "prompt", "explanation", "age_min", "age_max",
    "difficulty", "origin", "options", "media_path", "editorial_review",
}
OPTION_KEYS = {"text", "is_correct"}
EDITORIAL_REVIEW_KEYS = {"status", "reviewer", "review_date", "evidence"}


def _is_mapping(value: object) -> bool:
    """Comprueba si un valor es un objeto tipo diccionario."""
    return isinstance(value, Mapping)


def _check_keys(value: Mapping, required: set[str], allowed: set[str],
                path: str, errors: list[str]) -> None:
    """Comprueba campos obligatorios y campos no reconocidos."""
    for key in sorted(required - value.keys()):
        errors.append(f"{path}: falta el campo obligatorio '{key}'.")
    for key in sorted(value.keys() - allowed):
        errors.append(f"{path}: campo no reconocido '{key}'.")


def _check_text(value: object, field: str, path: str, errors: list[str],
                *, required: bool = True) -> None:
    """Valida un campo de texto y su longitud máxima."""
    if not _is_mapping(value):
        errors.append(f"{path}: debe ser un objeto.")
        return
    if field not in value:
        return
    field_value = value[field]
    if field_value is None and not required:
        return
    if not isinstance(field_value, str):
        errors.append(f"{path}.{field}: debe ser texto.")
        return
    if not field_value.strip():
        errors.append(f"{path}.{field}: no puede estar vacío.")
        return
    limit = FIELD_LIMITS.get(field)
    if limit is not None and len(field_value) > limit:
        errors.append(f"{path}.{field}: supera el máximo de {limit} caracteres.")


def _check_optional_text(value: Mapping, field: str, limit_field: str,
                         path: str, errors: list[str]) -> None:
    """Valida un campo de texto opcional."""
    if field not in value or value[field] is None:
        return
    if not isinstance(value[field], str):
        errors.append(f"{path}.{field}: debe ser texto o null.")
        return
    if len(value[field]) > FIELD_LIMITS[limit_field]:
        errors.append(
            f"{path}.{field}: supera el máximo de {FIELD_LIMITS[limit_field]} caracteres."
        )


def _check_code(value: object, field: str, path: str, errors: list[str],
                max_length: int) -> None:
    """Valida un código identificador."""
    if not isinstance(value, str):
        errors.append(f"{path}.{field}: debe ser texto.")
    elif not value.strip():
        errors.append(f"{path}.{field}: no puede estar vacío.")
    elif len(value) > max_length:
        errors.append(f"{path}.{field}: supera el máximo de {max_length} caracteres.")


def _validate_editorial_review(question: Mapping, qpath: str,
                               origin: object, errors: list[str]) -> None:
    """Valida la trazabilidad editorial y bloquea IA sin revisión humana completa."""
    review = question.get("editorial_review")
    required_for_ai = origin == "ai_assisted"

    if review is None:
        if required_for_ai:
            errors.append(
                f"{qpath}.editorial_review: es obligatoria para preguntas ai_assisted."
            )
        return

    rpath = f"{qpath}.editorial_review"
    if not _is_mapping(review):
        errors.append(f"{rpath}: debe ser un objeto.")
        return

    _check_keys(review, {"status"}, EDITORIAL_REVIEW_KEYS, rpath, errors)
    status = review.get("status")
    if status not in EDITORIAL_REVIEW_STATUSES:
        errors.append(
            f"{rpath}.status: debe ser uno de {EDITORIAL_REVIEW_STATUSES}."
        )

    for field in ("reviewer", "evidence"):
        _check_text(review, field, rpath, errors, required=False)
    _check_text(review, "review_date", rpath, errors, required=False)

    review_date = review.get("review_date")
    valid_date = False
    if review_date is not None:
        if isinstance(review_date, str):
            try:
                valid_date = date.fromisoformat(review_date).isoformat() == review_date
            except ValueError:
                valid_date = False
        if not valid_date:
            errors.append(f"{rpath}.review_date: debe ser una fecha válida YYYY-MM-DD.")

    if required_for_ai:
        if status != "reviewed":
            errors.append(
                f"{rpath}.status: una pregunta ai_assisted debe tener estado 'reviewed'."
            )
        for field in ("reviewer", "evidence"):
            if not isinstance(review.get(field), str) or not review[field].strip():
                errors.append(
                    f"{rpath}.{field}: es obligatorio para publicar una pregunta ai_assisted."
                )
        if not valid_date:
            errors.append(
                f"{rpath}.review_date: es obligatoria para publicar una pregunta ai_assisted."
            )


def validate_package(data: object) -> list[str]:
    """Valida un paquete; una lista vacía indica que superó las validaciones."""
    errors: list[str] = []
    if not _is_mapping(data):
        return ["El contenido del paquete debe ser un objeto JSON."]

    _check_keys(data, PACKAGE_KEYS, PACKAGE_KEYS, "paquete", errors)
    if data.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
        errors.append(
            "schema_version: versión no compatible. "
            f"Se admiten {SUPPORTED_SCHEMA_VERSIONS}."
        )

    package = data.get("package")
    source = data.get("source")
    taxonomy = data.get("taxonomy")
    questions = data.get("questions")

    if not _is_mapping(package):
        errors.append("package: debe ser un objeto.")
    else:
        _check_keys(package, PACKAGE_METADATA_KEYS, PACKAGE_METADATA_KEYS,
                    "package", errors)
        uid = package.get("package_uid")
        try:
            parsed_uid = UUID(uid) if isinstance(uid, str) else None
            if parsed_uid is None or str(parsed_uid) != uid.lower():
                errors.append("package.package_uid: debe ser un UUID válido.")
        except ValueError:
            errors.append("package.package_uid: debe ser un UUID válido.")
        _check_text(package, "name", "package", errors)
        _check_text(package, "version", "package", errors)
        version = package.get("version")
        if isinstance(version, str) and not VERSION_PATTERN.fullmatch(version):
            errors.append("package.version: debe utilizar el formato X.Y.Z.")

    if not _is_mapping(source):
        errors.append("source: debe ser un objeto.")
    else:
        _check_keys(source, {"name", "license_code"}, SOURCE_KEYS, "source", errors)
        _check_text(source, "name", "source", errors)
        _check_text(source, "license_code", "source", errors)
        _check_optional_text(source, "license_url", "license_url", "source", errors)
        _check_optional_text(source, "attribution_text", "attribution_text", "source", errors)
        _check_optional_text(source, "url", "source_url", "source", errors)

    # Construir índice de competencias para validar las referencias de cada pregunta.
    competency_paths: set[tuple[str, str, str]] = set()
    if not _is_mapping(taxonomy):
        errors.append("taxonomy: debe ser un objeto.")
    else:
        _check_keys(taxonomy, {"categories"}, TAXONOMY_KEYS, "taxonomy", errors)
        categories = taxonomy.get("categories")
        if not isinstance(categories, list) or not categories:
            errors.append("taxonomy.categories: debe contener categorías.")
        else:
            category_codes: set[str] = set()
            for ci, category in enumerate(categories):
                cpath = f"taxonomy.categories[{ci}]"
                if not _is_mapping(category):
                    errors.append(f"{cpath}: debe ser un objeto.")
                    continue
                _check_keys(category, CATEGORY_KEYS, CATEGORY_KEYS, cpath, errors)
                code = category.get("code")
                _check_code(code, "code", cpath, errors, 40)
                if isinstance(code, str):
                    if code in category_codes:
                        errors.append(f"{cpath}.code: categoría duplicada '{code}'.")
                    category_codes.add(code)
                _check_text(category, "name", cpath, errors)
                topics = category.get("topics")
                if not isinstance(topics, list) or not topics:
                    errors.append(f"{cpath}.topics: debe contener temas.")
                    continue
                topic_codes: set[str] = set()
                for ti, topic in enumerate(topics):
                    tpath = f"{cpath}.topics[{ti}]"
                    if not _is_mapping(topic):
                        errors.append(f"{tpath}: debe ser un objeto.")
                        continue
                    _check_keys(topic, {"code", "name", "competencies"},
                                TOPIC_KEYS, tpath, errors)
                    topic_code = topic.get("code")
                    _check_code(topic_code, "code", tpath, errors, 60)
                    _check_text(topic, "name", tpath, errors)
                    _check_optional_text(topic, "description", "topic_description",
                                         tpath, errors)
                    if isinstance(topic_code, str):
                        if topic_code in topic_codes:
                            errors.append(
                                f"{tpath}.code: tema duplicado '{topic_code}' en la categoría."
                            )
                        topic_codes.add(topic_code)
                    competencies = topic.get("competencies")
                    if not isinstance(competencies, list) or not competencies:
                        errors.append(f"{tpath}.competencies: debe contener competencias.")
                        continue
                    competency_codes: set[str] = set()
                    for ki, competency in enumerate(competencies):
                        kpath = f"{tpath}.competencies[{ki}]"
                        if not _is_mapping(competency):
                            errors.append(f"{kpath}: debe ser un objeto.")
                            continue
                        _check_keys(competency, {"code", "name"}, COMPETENCY_KEYS,
                                    kpath, errors)
                        competency_code = competency.get("code")
                        _check_code(competency_code, "code", kpath, errors, 60)
                        _check_text(competency, "name", kpath, errors)
                        _check_optional_text(
                            competency, "description", "competency_description",
                            kpath, errors
                        )
                        if not isinstance(competency_code, str):
                            continue
                        if competency_code in competency_codes:
                            errors.append(
                                f"{kpath}.code: competencia duplicada "
                                f"'{competency_code}' en el tema."
                            )
                        competency_codes.add(competency_code)
                        if isinstance(code, str) and isinstance(topic_code, str):
                            competency_paths.add((code, topic_code, competency_code))

    if not isinstance(questions, list) or not questions:
        errors.append("questions: debe contener al menos una pregunta.")
        return errors

    question_codes: set[str] = set()
    for qi, question in enumerate(questions):
        qpath = f"questions[{qi}]"
        if not _is_mapping(question):
            errors.append(f"{qpath}: debe ser un objeto.")
            continue
        _check_keys(question, QUESTION_KEYS - {"media_path", "editorial_review"},
                    QUESTION_KEYS, qpath, errors)
        _check_text(question, "external_id", qpath, errors)
        external_id = question.get("external_id")
        if isinstance(external_id, str):
            if external_id in question_codes:
                errors.append(
                    f"{qpath}.external_id: código duplicado '{external_id}'."
                )
            question_codes.add(external_id)

        for field, max_length in (
            ("category_code", 40), ("topic_code", 60), ("competency_code", 60)
        ):
            _check_code(question.get(field), field, qpath, errors, max_length)

        for field in ("language", "prompt", "explanation"):
            _check_text(question, field, qpath, errors)
        _check_optional_text(question, "media_path", "media_path", qpath, errors)

        qtype = question.get("qtype")
        if qtype not in QUESTION_TYPES:
            errors.append(f"{qpath}.qtype: debe ser uno de {QUESTION_TYPES}.")

        origin = question.get("origin")
        if origin not in QUESTION_ORIGINS:
            errors.append(f"{qpath}.origin: debe ser uno de {QUESTION_ORIGINS}.")
        _validate_editorial_review(question, qpath, origin, errors)

        age_min = question.get("age_min")
        age_max = question.get("age_max")
        if (not isinstance(age_min, int) or isinstance(age_min, bool)
                or age_min < AGE_MIN or age_min > 255):
            errors.append(f"{qpath}.age_min: debe ser un entero entre 4 y 255.")
        if age_max is not None:
            if (not isinstance(age_max, int) or isinstance(age_max, bool)
                    or age_max > 255 or age_max < AGE_MIN):
                errors.append(
                    f"{qpath}.age_max: debe ser null o un entero entre 4 y 255."
                )
            elif isinstance(age_min, int) and not isinstance(age_min, bool) and age_max < age_min:
                errors.append(f"{qpath}.age_max: no puede ser menor que age_min.")

        difficulty = question.get("difficulty")
        if (not isinstance(difficulty, int) or isinstance(difficulty, bool)
                or not DIFFICULTY_MIN <= difficulty <= DIFFICULTY_MAX):
            errors.append(f"{qpath}.difficulty: debe ser un entero entre 1 y 5.")

        competency_key = (
            question.get("category_code"),
            question.get("topic_code"),
            question.get("competency_code"),
        )
        if all(isinstance(part, str) for part in competency_key):
            if competency_key not in competency_paths:
                errors.append(
                    f"{qpath}: la ruta categoría/tema/competencia no existe en la taxonomía."
                )

        options = question.get("options")
        if not isinstance(options, list):
            errors.append(f"{qpath}.options: debe ser una lista.")
            continue
        if not 2 <= len(options) <= 6:
            errors.append(f"{qpath}.options: debe contener entre 2 y 6 opciones.")
        correct_count = 0
        for oi, option in enumerate(options):
            opath = f"{qpath}.options[{oi}]"
            if not _is_mapping(option):
                errors.append(f"{opath}: debe ser un objeto.")
                continue
            _check_keys(option, OPTION_KEYS, OPTION_KEYS, opath, errors)
            _check_text(option, "text", opath, errors)
            is_correct = option.get("is_correct")
            if not isinstance(is_correct, bool):
                errors.append(f"{opath}.is_correct: debe ser true o false.")
            elif is_correct:
                correct_count += 1
        if correct_count != 1:
            errors.append(
                f"{qpath}.options: debe existir exactamente una respuesta correcta."
            )
        if qtype == "true_false" and len(options) != 2:
            errors.append(
                f"{qpath}: una pregunta true_false debe tener exactamente dos opciones."
            )
    return errors
