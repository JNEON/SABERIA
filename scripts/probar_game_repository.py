from sqlalchemy import and_, or_, select
from sqlalchemy.orm import aliased

from saberia.config.settings import load_settings
from saberia.persistence.database import (
    create_engine_from_settings,
    create_session_factory,
)
from saberia.persistence.models.questions import Question, QuestionOption
from saberia.persistence.repositories.game_repository import GameRepository


def buscar_pregunta_con_dos_opciones(session):
    """Busca una pregunta publicada con una opción correcta y otra incorrecta."""
    correcta = aliased(QuestionOption)
    incorrecta = aliased(QuestionOption)

    statement = (
        select(
            Question.id,
            correcta.id.label("correct_option_id"),
            incorrecta.id.label("incorrect_option_id"),
        )
        .join(
            correcta,
            and_(
                correcta.question_id == Question.id,
                correcta.is_correct.is_(True),
            ),
        )
        .join(
            incorrecta,
            and_(
                incorrecta.question_id == Question.id,
                incorrecta.is_correct.is_(False),
            ),
        )
        .where(
            Question.status == "published",
            Question.explanation.is_not(None),
            Question.age_min <= 8,
            or_(Question.age_max.is_(None), Question.age_max >= 8),
            Question.language == "es",
        )
        .order_by(Question.id)
        .limit(1)
    )
    return session.execute(statement).first()


def main() -> None:
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)
    repository = GameRepository()

    connection = engine.connect()
    transaction = connection.begin()
    session = session_factory(bind=connection)

    try:
        question = buscar_pregunta_con_dos_opciones(session)
        if question is None:
            raise RuntimeError(
                "No se encontró una pregunta publicada en español, válida "
                "para 10 años y con opciones correcta e incorrecta. "
                "Verifica el banco de preguntas."
            )

        game = repository.create_game(
            session,
            mode="roulette",
            play_style="competitive",
            language="es",
            rng_seed=20261210,
            config={"end_mode": "rounds", "target": 1},
            players=[
                {
                    "display_name": "SABERIA TEST A",
                    "age_band": "7-9",
                    "difficulty": 1,
                    "timer_seconds": 20,
                },
                {
                    "display_name": "SABERIA TEST B",
                    "age_band": "7-9",
                    "difficulty": 1,
                    "timer_seconds": 20,
                },
            ],
        )
        session.flush()

        participants = sorted(game.game_players, key=lambda item: item.seat)
        first_player, second_player = participants

        repository.register_turn(
            session,
            game_id=game.id,
            game_player_id=first_player.id,
            turn_no=1,
            round_no=1,
            question_id=question.id,
            selected_option_id=question.correct_option_id,
            outcome="correct",
            points_awarded=1,
            response_ms=4500,
            hint_used=False,
        )
        repository.register_turn(
            session,
            game_id=game.id,
            game_player_id=second_player.id,
            turn_no=2,
            round_no=1,
            question_id=question.id,
            selected_option_id=question.incorrect_option_id,
            outcome="incorrect",
            points_awarded=0,
            response_ms=7000,
            hint_used=True,
        )

        target_reached = repository.save_round(
            session,
            game_id=game.id,
            round_no=1,
        )
        assert target_reached is True, "La meta de una ronda debía alcanzarse."

        summary = repository.get_game_summary(session, game_id=game.id)
        summary_by_name = {item["player_name"]: item for item in summary}

        assert summary_by_name["SABERIA TEST A"]["score"] == 1 
        assert summary_by_name["SABERIA TEST A"]["correct_answers"] == 1
        assert summary_by_name["SABERIA TEST B"]["score"] == 0
        assert summary_by_name["SABERIA TEST B"]["incorrect_answers"] == 1
        assert summary_by_name["SABERIA TEST B"]["hints_used"] == 1

        final_summary = repository.finish_game(session, game_id=game.id)
        final_by_name = {item["player_name"]: item for item in final_summary}

        for item in final_summary:
            print(
                f'{item["player_name"]}: puntaje={item["score"]}, '
                f'correctas={item["correct_answers"]}, '
                f'incorrectas={item["incorrect_answers"]}, '
                f'pistas={item["hints_used"]}'
            )
        assert game.status == "finished"
        assert game.ended_at is not None

        print("PRUEBA DE INTEGRACIÓN SUPERADA")
        print(f"Pregunta utilizada: {question.id}")
        print(f"Partida temporal: {game.id}")
        print(f"Meta de ronda alcanzada: {target_reached}")
        for item in final_summary:
            print(
                f'{item["player_name"]}: puntaje={item["score"]}, '
                f'correctas={item["correct_answers"]}, '
                f'incorrectas={item["incorrect_answers"]}, '
                f'pistas={item["hints_used"]}'
            )
        print("Los registros de prueba se revertirán al terminar.")

    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()
        engine.dispose()


if __name__ == "__main__":
    main()
