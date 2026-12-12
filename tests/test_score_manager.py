"""Pruebas del resumen estadístico por jugador."""

from saberia.domain.entities import AnswerRecord
from saberia.domain.enums import AnswerStatus
from saberia.engine.score_manager import ScoreManager


def record(player_id, question_id, status, used_hint=False):
    selected = "A" if status in (AnswerStatus.CORRECT, AnswerStatus.INCORRECT) else None
    return AnswerRecord(
        player_id=player_id,
        question_id=question_id,
        status=status,
        selected_option_id=selected,
        elapsed_seconds=3.0,
        used_hint=used_hint,
    )


def test_player_summary_counts_answers_points_and_hints():
    manager = ScoreManager(("P-001", "P-002"))
    manager.register_answer(record("P-001", "Q-1", AnswerStatus.CORRECT))
    manager.register_answer(record("P-001", "Q-2", AnswerStatus.INCORRECT, True))
    manager.register_answer(record("P-001", "Q-3", AnswerStatus.SKIPPED))
    manager.register_answer(record("P-001", "Q-4", AnswerStatus.TIMEOUT))

    summary = manager.get_player_summary("P-001")
    assert summary.score == 1
    assert summary.correct_answers == 1
    assert summary.incorrect_answers == 1
    assert summary.skipped_answers == 1
    assert summary.timed_out_answers == 1
    assert summary.hints_used == 1


def test_unplayed_player_appears_with_zero_values():
    manager = ScoreManager(("P-001", "P-002"))

    summaries = manager.get_all_summaries()
    assert summaries["P-002"].score == 0
    assert summaries["P-002"].correct_answers == 0
    assert summaries["P-002"].hints_used == 0
