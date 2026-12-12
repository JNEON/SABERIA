"""Procesamiento de respuestas durante una partida de SABERIA."""

from saberia.domain.entities import AnswerRecord, Player, Question
from saberia.domain.enums import AnswerStatus
from saberia.domain.rules import ensure_question_allowed, evaluate_answer


class AnswerProcessor:
    """Procesa respuestas y genera sus respectivos registros."""

    def process_selection(
        self,
        player: Player,
        question: Question,
        selected_option_id: str,
        elapsed_seconds: float,
        used_hint: bool = False,
    ) -> AnswerRecord:
        """Procesa una opción seleccionada por el participante."""

        ensure_question_allowed(player, question)

        status = evaluate_answer(question, selected_option_id)

        return AnswerRecord(
            player_id=player.player_id,
            question_id=question.question_id,
            status=status,
            selected_option_id=selected_option_id,
            elapsed_seconds=elapsed_seconds,
            used_hint=used_hint,
        )

    def process_skip(
        self,
        player: Player,
        question: Question,
        elapsed_seconds: float,
    ) -> AnswerRecord:
        """Registra una pregunta omitida."""

        ensure_question_allowed(player, question)

        return AnswerRecord(
            player_id=player.player_id,
            question_id=question.question_id,
            status=AnswerStatus.SKIPPED,
            selected_option_id=None,
            elapsed_seconds=elapsed_seconds,
        )

    def process_timeout(
        self,
        player: Player,
        question: Question,
        elapsed_seconds: float,
    ) -> AnswerRecord:
        """Registra una pregunta cuyo tiempo se agotó."""

        ensure_question_allowed(player, question)

        return AnswerRecord(
            player_id=player.player_id,
            question_id=question.question_id,
            status=AnswerStatus.TIMEOUT,
            selected_option_id=None,
            elapsed_seconds=elapsed_seconds,
        )