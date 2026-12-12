"""Gestión de clasificación final y desempate en muerte súbita."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field

from saberia.domain.entities import AnswerRecord
from saberia.domain.enums import AnswerStatus, Difficulty
from saberia.domain.rules import standings_sort_key
from saberia.engine.score_manager import PlayerScoreSummary


@dataclass(frozen=True)
class TieBreakCriteria:
    """Categoría y dificultad aleatorias compartidas en una ronda de desempate."""

    round_no: int
    category_code: str
    difficulty: Difficulty


@dataclass(frozen=True)
class StandingsEntry:
    """Posición final de un participante en el podio."""

    rank: int
    player_id: str
    score: int
    hints_used: int
    won_tie_breaker: bool = False


@dataclass
class TieBreakerSession:
    """Controla una final de muerte súbita entre jugadores empatados en cabeza."""

    contender_ids: tuple[str, ...]
    available_categories: tuple[str, ...]
    rng_seed: int | None = None
    round_no: int = 0
    active_contender_ids: list[str] = field(init=False)
    current_criteria: TieBreakCriteria | None = field(default=None, init=False)
    _round_outcomes: dict[str, AnswerStatus] = field(default_factory=dict, init=False)
    _winner_id: str | None = field(default=None, init=False)
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if len(self.contender_ids) < 2:
            raise ValueError("La muerte súbita requiere al menos dos empatados.")
        if len(set(self.contender_ids)) != len(self.contender_ids):
            raise ValueError("No puede haber participantes duplicados en desempate.")
        if not self.available_categories:
            raise ValueError("Debe existir al menos una categoría disponible.")

        self.active_contender_ids = list(self.contender_ids)
        self._rng = random.Random(self.rng_seed)
        self._start_next_round()

    @property
    def is_resolved(self) -> bool:
        return self._winner_id is not None

    @property
    def winner_id(self) -> str | None:
        return self._winner_id

    @property
    def pending_player_ids(self) -> tuple[str, ...]:
        return tuple(
            player_id
            for player_id in self.active_contender_ids
            if player_id not in self._round_outcomes
        )

    @property
    def next_player_id(self) -> str | None:
        pending = self.pending_player_ids
        return pending[0] if pending else None

    def reroll_criteria(self) -> TieBreakCriteria:
        """Sortea otra pareja categoría/dificultad si la actual no tiene banco."""
        if self.is_resolved or self.current_criteria is None:
            raise ValueError("No hay una ronda activa de desempate para reasignar.")
        if self._round_outcomes:
            raise ValueError(
                "No se puede cambiar categoría o dificultad con turnos ya jugados en la ronda."
            )

        self.current_criteria = self._draw_criteria(self.round_no)
        return self.current_criteria

    def register_tie_break_answer(self, record: AnswerRecord) -> bool:
        """Registra una respuesta de muerte súbita sin pistas ni puntaje regular.

        Devuelve True si el desempate ya tiene ganador definitivo.
        """
        if self.is_resolved:
            raise ValueError("El desempate ya tiene un ganador.")
        if record.used_hint:
            raise ValueError("No se permiten pistas durante la muerte súbita.")
        if record.player_id not in self.active_contender_ids:
            raise ValueError("El participante no está activo en esta ronda de desempate.")
        if record.player_id in self._round_outcomes:
            raise ValueError("El participante ya respondió en esta ronda de desempate.")

        self._round_outcomes[record.player_id] = record.status

        if len(self._round_outcomes) == len(self.active_contender_ids):
            self._evaluate_round()

        return self.is_resolved

    def _draw_criteria(self, round_no: int) -> TieBreakCriteria:
        category_code = self._rng.choice(self.available_categories)
        difficulty = self._rng.choice(tuple(Difficulty))
        return TieBreakCriteria(
            round_no=round_no,
            category_code=category_code,
            difficulty=difficulty,
        )

    def _start_next_round(self) -> None:
        self.round_no += 1
        self._round_outcomes.clear()
        self.current_criteria = self._draw_criteria(self.round_no)

    def _evaluate_round(self) -> None:
        survivors = [
            player_id
            for player_id in self.active_contender_ids
            if self._round_outcomes[player_id] == AnswerStatus.CORRECT
        ]

        if len(survivors) == 1:
            self._winner_id = survivors[0]
            self.active_contender_ids = survivors
            return

        if len(survivors) > 1:
            self.active_contender_ids = survivors

        # Si todos fallaron (len(survivors) == 0), continúan los mismos activos.
        self._start_next_round()


def find_first_place_tie(
    summaries: Sequence[PlayerScoreSummary],
) -> tuple[str, ...]:
    """Devuelve los player_id empatados en el primer lugar por puntaje y pistas.

    Si hay un único líder tras comparar puntaje y menos pistas, devuelve tupla vacía.
    """
    if not summaries:
        raise ValueError("Se requiere al menos un resumen de jugador.")

    ordered = sorted(
        summaries,
        key=lambda item: standings_sort_key(item.score, item.hints_used),
    )
    best_key = standings_sort_key(ordered[0].score, ordered[0].hints_used)
    tied = tuple(
        item.player_id
        for item in ordered
        if standings_sort_key(item.score, item.hints_used) == best_key
    )
    return tied if len(tied) > 1 else ()


def build_final_standings(
    summaries: Sequence[PlayerScoreSummary],
    *,
    tie_breaker_winner_id: str | None = None,
) -> list[StandingsEntry]:
    """Construye la clasificación final aplicando puntaje, pistas y ganador de desempate."""
    if not summaries:
        raise ValueError("Se requiere al menos un resumen de jugador.")

    ordered = sorted(
        summaries,
        key=lambda item: (
            0 if item.player_id == tie_breaker_winner_id else 1,
            standings_sort_key(item.score, item.hints_used),
        ),
    )

    standings: list[StandingsEntry] = []
    previous_key: tuple[int, int, int] | None = None
    current_rank = 0

    for idx, item in enumerate(ordered, start=1):
        is_tb_winner = item.player_id == tie_breaker_winner_id
        effective_key = (
            0 if is_tb_winner else 1,
            -item.score,
            item.hints_used,
        )
        if effective_key != previous_key:
            current_rank = idx
            previous_key = effective_key

        standings.append(
            StandingsEntry(
                rank=current_rank,
                player_id=item.player_id,
                score=item.score,
                hints_used=item.hints_used,
                won_tie_breaker=is_tb_winner,
            )
        )

    return standings