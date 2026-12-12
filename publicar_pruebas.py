from saberia.config.settings import load_settings
from saberia.persistence.database import (
    create_engine_from_settings,
    create_session_factory,
    session_scope,
)
from saberia.persistence.repositories.question_repository import (
    QuestionRepository,
)


def main():
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    factory = create_session_factory(engine)
    repository = QuestionRepository()

    try:
        with session_scope(factory) as session:
            for question_id in (4, 5):
                repository.publish_question(session, question_id)
                print(f"Pregunta {question_id} publicada correctamente.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()