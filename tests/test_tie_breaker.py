"""Pruebas unitarias para pistas y desempate en muerte súbita."""

import random

import pytest

from saberia.domain.entities import AnswerRecord, Question, QuestionOption
from saberia.domain.enums import AnswerStatus, Difficulty, QuestionType
from saberia.domain.rules import is_hint_available, select_hint_removed_options
from saberia.engine.score_manager import PlayerScoreSummary
from saberia.engine.tie_breaker import (
    TieBreakerSession,
    build_final_standings,
    find_first_place_tie,
)


def _make_question(
    num_options: int = 4,
    qtype: QuestionType = QuestionType.SINGLE_CHOICE,
) -> Question:
    options = tuple(
        QuestionOption(option_id=f"opt-{i}", text=f"Opción {i}")
        for i in range(1, num_options + 1)
    )
    return Question(
        question_id="q-1",
        statement="Pregunta de prueba",
        competency_id="comp-1",
        age_min=4,
        age_max=None,
        difficulty=Difficulty.BASIC,
        question_type=qtype,
        options=options,
        correct_option_id="opt-1",
        explanation="Explicación",
    )


def _summary(player_id: str, score: int, hints_used: int = 0) -> PlayerScoreSummary:
    return PlayerScoreSummary(
        player_id=player_id,
        score=score,
        correct_answers=score,
        incorrect_answers=0,
        skipped_answers=0,
        timed_out_answers=0,
        hints_used=hints_used,
    )


def test_hint_removes_two_incorrect_options_when_four_exist() -> None:
    question = _make_question(4)
    assert is_hint_available(question) is True

    removed = select_hint_removed_options(question, rng=random.Random(42))
    assert len(removed) == 2
    assert "opt-1" not in removed
    assert set(removed).issubset({"opt-2", "opt-3", "opt-4"})


def test_hint_removes_one_incorrect_option_when_three_exist() -> None:
    question = _make_question(3)
    removed = select_hint_removed_options(question, rng=random.Random(42))
    assert len(removed) == 1
    assert "opt-1" not in removed


def test_hint_rejected_for_true_false() -> None:
    question = _make_question(2, qtype=QuestionType.TRUE_FALSE)
    assert is_hint_available(question) is False
    with pytest.raises(ValueError):
        select_hint_removed_options(question)


def test_tie_broken_by_fewer_hints_without_sudden_death() -> None:
    summaries = [
        _summary("p1", score=5, hints_used=2),
        _summary("p2", score=5, hints_used=0),
        _summary("p3", score=3, hints_used=0),
    ]
    assert find_first_place_tie(summaries) == ()
    standings = build_final_standings(summaries)
    assert [entry.player_id for entry in standings] == ["p2", "p1", "p3"]
    assert [entry.rank for entry in standings] == [1, 2, 3]


def test_sudden_death_shares_category_and_difficulty_and_resolves_winner() -> None:
    summaries = [
        _summary("p1", score=4, hints_used=1),
        _summary("p2", score=4, hints_used=1),
        _summary("p3", score=2, hints_used=0),
    ]
    tied = find_first_place_tie(summaries)
    assert tied == ("p1", "p2")

    tb = TieBreakerSession(
        contender_ids=tied,
        available_categories=("SCI", "HIS", "NAT"),
        rng_seed=10,
    )
    assert tb.round_no == 1
    assert tb.current_criteria is not None
    assert tb.current_criteria.category_code in {"SCI", "HIS", "NAT"}

    # Ronda 1: ambos fallan -> nadie sale, avanza a ronda 2 con nueva categoría/dificultad
    assert (
        tb.register_tie_break_answer(
            AnswerRecord("p1", "q-10", AnswerStatus.INCORRECT, "opt-2", 4.0)
        )
        is False
    )
    assert (
        tb.register_tie_break_answer(
            AnswerRecord("p2", "q-11", AnswerStatus.TIMEOUT, None, 15.0)
        )
        is False
    )
    assert tb.round_no == 2
    assert tb.active_contender_ids == ["p1", "p2"]

    # Ronda 2: p2 acierta y p1 falla -> gana p2
    assert (
        tb.register_tie_break_answer(
            AnswerRecord("p1", "q-12", AnswerStatus.INCORRECT, "opt-3", 5.0)
        )
        is False
    )
    assert (
        tb.register_tie_break_answer(
            AnswerRecord("p2", "q-13", AnswerStatus.CORRECT, "opt-1", 3.2)
        )
        is True
    )
    assert tb.winner_id == "p2"

    standings = build_final_standings(summaries, tie_breaker_winner_id=tb.winner_id)
    assert [(s.rank, s.player_id, s.won_tie_breaker) for s in standings] == [
        (1, "p2", True),
        (2, "p1", False),
        (3, "p3", False),
    ]


def test_sudden_death_forbids_hints() -> None:
    tb = TieBreakerSession(
        contender_ids=("p1", "p2"),
        available_categories=("SCI",),
        rng_seed=1,
    )
    with pytest.raises(ValueError, match="pistas"):
        tb.register_tie_break_answer(
            AnswerRecord("p1", "q-10", AnswerStatus.CORRECT, "opt-1", 2.0, used_hint=True)
        )