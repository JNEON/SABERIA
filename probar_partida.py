from saberia.config.settings import load_settings
from saberia.domain.entities import GameSession
from saberia.domain.enums import Difficulty
from saberia.engine.game_question_manager import GameQuestionManager
from saberia.persistence.database import (
    create_engine_from_settings,
    create_session_factory,
    session_scope,
)


def main():
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    factory = create_session_factory(engine)

    manager = GameQuestionManager()

    partida = GameSession(
        session_id="PARTIDA-001",
        player_ids=("JUGADOR-01", "JUGADOR-02"),
    )

    try:
        with session_scope(factory) as session:
            for turno in range(1, 4):
                print(f"\n--- TURNO {turno} ---")

                question = manager.get_next_question(
                    session,
                    partida,
                    age=8,
                    language="es",
                    category_code="MAT",
                    difficulty=Difficulty.VERY_BASIC,
                )

                if question is None:
                    print("No quedan preguntas disponibles.")
                    break

                print(f"Pregunta ID: {question.question_id}")
                print(question.statement)
                print(f"Preguntas registradas: {partida.asked_question_ids}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()