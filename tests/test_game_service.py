"""Pruebas integrales de GameService (flujo completo, pistas, rondas y desempate)."""

from dataclasses import fields

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.mysql import (
    BIGINT,
    CHAR,
    DATETIME,
    INTEGER,
    SMALLINT,
    TINYINT,
)
from sqlalchemy.dialects.mysql import JSON as MYSQL_JSON
from sqlalchemy.ext.compiler import compiles

from saberia.application.dto import PlayerSetupDTO, TurnQuestionDTO
from saberia.application.game_service import GameService
from saberia.domain.enums import AnswerStatus, Difficulty, GameEndMode
from saberia.persistence.base import Base
from saberia.persistence.database import create_session_factory, session_scope
from saberia.persistence.models import (
    Category,
    Competency,
    Question,
    QuestionOption,
    QuestionPackage,
    QuestionSource,
    Topic,
)


@compiles(TINYINT, "sqlite")
@compiles(SMALLINT, "sqlite")
@compiles(INTEGER, "sqlite")
@compiles(BIGINT, "sqlite")
def _compile_sqlite_int(type_, compiler, **kw):
    return "INTEGER"


@compiles(DATETIME, "sqlite")
def _compile_sqlite_datetime(type_, compiler, **kw):
    return "DATETIME"


@compiles(CHAR, "sqlite")
def _compile_sqlite_char(type_, compiler, **kw):
    return "CHAR"


@compiles(MYSQL_JSON, "sqlite")
def _compile_sqlite_json(type_, compiler, **kw):
    return "JSON"


@pytest.fixture()
def session_factory():
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)

    with session_scope(factory) as db:
        source = QuestionSource(name="Banco Prueba", license_code="CC-BY-4.0")
        db.add(source)
        db.flush()

        pkg = QuestionPackage(
            package_uid="11111111-1111-1111-1111-111111111111",
            name="Paquete Base",
            version="1.0.0",
            source_id=source.id,
            checksum_sha256="a" * 64,
        )
        db.add(pkg)
        db.flush()

        cat = Category(code="SCI", name="Ciencias")
        db.add(cat)
        db.flush()

        topic = Topic(category_id=cat.id, code="BIO", name="Biología")
        db.add(topic)
        db.flush()

        comp = Competency(topic_id=topic.id, code="C1", name="Seres vivos")
        db.add(comp)
        db.flush()

        for idx in range(1, 13):
            q = Question(
                package_id=pkg.id,
                competency_id=comp.id,
                external_id=f"Q-{idx}",
                language="es",
                qtype="single_choice",
                prompt=f"Pregunta número {idx}",
                explanation=f"Explicación educativa {idx}",
                age_min=4,
                age_max=None,
                difficulty=Difficulty.BASIC.value,
                origin="own",
                status="published",
                content_hash=f"{idx:064d}",
            )
            db.add(q)
            db.flush()

            for pos in range(1, 5):
                db.add(
                    QuestionOption(
                        question_id=q.id,
                        position=pos,
                        text=f"Opción {pos} de Q-{idx}",
                        is_correct=(pos == 1),
                    )
                )
        db.flush()

    return factory


def _correct_option_id(session_factory, question_id: str) -> str:
    with session_scope(session_factory) as db:
        q = db.get(Question, int(question_id))
        assert q is not None
        return str(next(opt.id for opt in q.options if opt.is_correct))


def _wrong_option_id(session_factory, question_id: str) -> str:
    with session_scope(session_factory) as db:
        q = db.get(Question, int(question_id))
        assert q is not None
        return str(next(opt.id for opt in q.options if not opt.is_correct))


def test_turn_question_dto_never_exposes_correct_answer() -> None:
    dto_fields = {f.name for f in fields(TurnQuestionDTO)}
    assert "correct_option_id" not in dto_fields


def test_full_game_with_hint_round_resume_and_sudden_death(session_factory) -> None:
    service = GameService(session_factory)
    state = service.start_game(
        [
            PlayerSetupDTO(name="Sofía", age=8, difficulty=Difficulty.BASIC, timer_seconds=20),
            PlayerSetupDTO(name="Carlos", age=35, difficulty=Difficulty.BASIC, timer_seconds=30),
        ],
        mode="roulette",
        end_mode=GameEndMode.ROUNDS,
        target=1,
        rng_seed=7,
    )
    assert state.phase == "playing"
    assert state.current_player is not None
    assert state.current_player.name == "Sofía"

    # Turno 1: Sofía usa pista y acierta (+1 punto, 1 pista)
    q1 = service.draw_question_for_current_turn(category_code="SCI")
    assert q1.hint_available is True
    q1_hinted = service.request_hint()
    removed = [o for o in q1_hinted.options if o.removed_by_hint]
    assert len(removed) == 2

    outcome1 = service.submit_answer(
        _correct_option_id(session_factory, q1.question_id),
        elapsed_seconds=4.5,
    )
    assert outcome1.status == AnswerStatus.CORRECT
    assert outcome1.points_awarded == 1
    assert outcome1.round_ready_to_save is False

    # Turno 2: Carlos usa pista y también acierta (+1 punto, 1 pista -> empate exacto)
    q2 = service.draw_question_for_current_turn(category_code="SCI")
    service.request_hint()
    outcome2 = service.submit_answer(
        _correct_option_id(session_factory, q2.question_id),
        elapsed_seconds=6.0,
    )
    assert outcome2.status == AnswerStatus.CORRECT
    assert outcome2.round_ready_to_save is True

    # Guardar ronda 1 y probar reanudación desde una instancia nueva de GameService
    assert outcome2.status == AnswerStatus.CORRECT
    assert outcome2.round_ready_to_save is True
    assert service.get_state().phase == "round_complete"

    # Guardar ronda 1 y probar reanudación desde una instancia nueva de GameService
    saved_state = service.save_round()
    assert saved_state.phase == "playing"
    assert saved_state.saved_rounds == 1
    assert saved_state.limit_reached is True

    resumed_service = GameService(session_factory)
    active_list = resumed_service.list_active_games()
    assert len(active_list) == 1
    resumed_state = resumed_service.resume_game(active_list[0].game_id)
    assert resumed_state.saved_rounds == 1

    # Intentar finalizar -> activa muerte súbita por empate 1-1 con 1 pista cada uno
    tb_state = resumed_service.finish_game()
    assert tb_state.phase == "tie_breaker"
    assert tb_state.tie_round_no == 1
    assert tb_state.tie_category_code == "SCI"

    # Desempate: Sofía acierta, Carlos falla
    tb_q1 = resumed_service.draw_question_for_current_turn()
    assert tb_q1.is_tie_breaker is True
    assert tb_q1.hint_available is False
    resumed_service.submit_answer(
        _correct_option_id(session_factory, tb_q1.question_id),
        elapsed_seconds=3.0,
    )

    tb_q2 = resumed_service.draw_question_for_current_turn()
    tb_out2 = resumed_service.submit_answer(
        _wrong_option_id(session_factory, tb_q2.question_id),
        elapsed_seconds=5.0,
    )
    assert tb_out2.tie_breaker_resolved is True

    final_state = resumed_service.finish_game()
    assert final_state.phase == "finished"
    summary_rows = [
        (row.rank, row.player_name, row.score, row.won_tie_breaker)
        for row in final_state.standings
    ]
    assert summary_rows == [
        (1, "Sofía", 1, True),
        (2, "Carlos", 1, False),
    ]