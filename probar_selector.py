from saberia.config.settings import load_settings
from saberia.persistence.database import (
    create_engine_from_settings,
    create_session_factory,
    session_scope,
)
from saberia.domain.enums import Difficulty
from saberia.engine.question_selector import QuestionSelector


def main():
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    factory = create_session_factory(engine)
    selector = QuestionSelector()

    try:
        with session_scope(factory) as session:
            first = selector.select_question(
                session,
                age=8,
                language="es",
                category_code="MAT",
                difficulty=Difficulty.VERY_BASIC,
                excluded_question_ids=(),
            )

            if first is None:
                print("No hay preguntas disponibles.")
                return

            print(f"Primera pregunta: {first.question_id}")
            print(first.statement)

            second = selector.select_question(
                session,
                age=8,
                language="es",
                category_code="MAT",
                difficulty=Difficulty.VERY_BASIC,
                excluded_question_ids=(first.question_id,),
            )

            if second is None:
                print("No hay una segunda pregunta disponible.")
                return

            print(f"\nSegunda pregunta: {second.question_id}")
            print(second.statement)

            assert first.question_id != second.question_id

            print("\nCorrecto: no se repitió la pregunta.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()