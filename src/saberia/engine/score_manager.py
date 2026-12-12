"""Administración de puntuaciones de SABERIA."""

from saberia.domain.entities import AnswerRecord
from saberia.domain.rules import calculate_score


class ScoreManager:
    """Controla las puntuaciones acumuladas por participante."""

    def __init__(self) -> None:
        self._scores: dict[str, int] = {}
        self._records: list[AnswerRecord] = []
        self._processed_answers: set[tuple[str, str]] = set()

    def register_answer(self, record: AnswerRecord) -> int:
        """Registra una respuesta y actualiza la puntuación del jugador."""

        answer_key = (record.player_id, record.question_id)

        if answer_key in self._processed_answers:
            raise ValueError(
                "Esta respuesta ya fue procesada para el participante."
            )

        points = calculate_score(record.status)

        self._scores[record.player_id] = (
            self._scores.get(record.player_id, 0) + points
        )

        self._records.append(record)
        self._processed_answers.add(answer_key)

        return points

    def get_score(self, player_id: str) -> int:
        """Devuelve la puntuación de un participante."""

        return self._scores.get(player_id, 0)

    def get_all_scores(self) -> dict[str, int]:
        """Devuelve las puntuaciones de todos los participantes."""

        return self._scores.copy()

    @property
    def records(self) -> tuple[AnswerRecord, ...]:
        """Devuelve los registros de respuestas de la partida."""

        return tuple(self._records)