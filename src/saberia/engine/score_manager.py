"""Administración de puntuaciones y estadísticas por participante."""

from dataclasses import dataclass

from saberia.domain.entities import AnswerRecord
from saberia.domain.enums import AnswerStatus
from saberia.domain.rules import calculate_score


@dataclass(frozen=True)
class PlayerScoreSummary:
    """Resumen de rendimiento de un participante en la partida."""

    player_id: str
    score: int
    correct_answers: int
    incorrect_answers: int
    skipped_answers: int
    timed_out_answers: int
    hints_used: int


class ScoreManager:
    """Controla puntuaciones, respuestas y ayudas de cada participante."""

    def __init__(self, player_ids: tuple[str, ...] = ()) -> None:
        self._scores = {player_id: 0 for player_id in player_ids}
        self._records: list[AnswerRecord] = []
        self._processed_answers: set[tuple[str, str]] = set()

    def register_answer(self, record: AnswerRecord) -> int:
        answer_key = (record.player_id, record.question_id)
        if answer_key in self._processed_answers:
            raise ValueError("Esta respuesta ya fue procesada para el participante.")

        points = calculate_score(record.status)
        self._scores[record.player_id] = self._scores.get(record.player_id, 0) + points
        self._records.append(record)
        self._processed_answers.add(answer_key)
        return points

    def get_score(self, player_id: str) -> int:
        return self._scores.get(player_id, 0)

    def get_all_scores(self) -> dict[str, int]:
        return self._scores.copy()

    def get_player_summary(self, player_id: str) -> PlayerScoreSummary:
        records = [record for record in self._records if record.player_id == player_id]
        return PlayerScoreSummary(
            player_id=player_id,
            score=self.get_score(player_id),
            correct_answers=sum(r.status == AnswerStatus.CORRECT for r in records),
            incorrect_answers=sum(r.status == AnswerStatus.INCORRECT for r in records),
            skipped_answers=sum(r.status == AnswerStatus.SKIPPED for r in records),
            timed_out_answers=sum(r.status == AnswerStatus.TIMEOUT for r in records),
            hints_used=sum(r.used_hint for r in records),
        )

    def get_all_summaries(self) -> dict[str, PlayerScoreSummary]:
        player_ids = dict.fromkeys([*self._scores, *(r.player_id for r in self._records)])
        return {player_id: self.get_player_summary(player_id) for player_id in player_ids}

    @property
    def records(self) -> tuple[AnswerRecord, ...]:
        return tuple(self._records)
