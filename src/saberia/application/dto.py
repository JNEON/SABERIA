"""Objetos de transferencia de datos (DTO) entre GameService y la interfaz."""

from __future__ import annotations

from dataclasses import dataclass

from saberia.domain.enums import AgeGroup, AnswerStatus, Difficulty, GameEndMode, QuestionType


@dataclass(frozen=True)
class PlayerSetupDTO:
    """Datos iniciales de un participante al crear una partida."""

    name: str
    age: int
    difficulty: Difficulty = Difficulty.BASIC
    timer_seconds: int = 30


@dataclass(frozen=True)
class ParticipantDTO:
    """Estado actual de un jugador dentro de una partida."""

    game_player_id: int
    seat: int
    name: str
    age: int
    age_group: AgeGroup
    difficulty: Difficulty
    timer_seconds: int
    score: int
    hints_used: int
    completed_current_round: bool


@dataclass(frozen=True)
class CategoryDTO:
    """Categoría académica disponible para jugar."""

    code: str
    name: str


@dataclass(frozen=True)
class QuestionOptionViewDTO:
    """Opción de respuesta sin exponer cuál es la correcta."""

    option_id: str
    text: str
    removed_by_hint: bool = False


@dataclass(frozen=True)
class TurnQuestionDTO:
    """Pregunta lista para presentar al jugador en turno (sin respuesta correcta)."""

    game_id: int
    game_player_id: int
    player_name: str
    age_group: AgeGroup
    round_no: int
    turn_no: int
    timer_seconds: int
    question_id: str
    statement: str
    question_type: QuestionType
    difficulty: Difficulty
    options: tuple[QuestionOptionViewDTO, ...]
    hint_available: bool
    hint_used: bool
    is_tie_breaker: bool = False
    tie_round_no: int | None = None
    tie_category_code: str | None = None


@dataclass(frozen=True)
class TurnOutcomeDTO:
    """Resultado tras responder, omitir o agotar el tiempo de un turno."""

    game_player_id: int
    player_name: str
    question_id: str
    status: AnswerStatus
    selected_option_id: str | None
    correct_option_id: str
    explanation: str
    points_awarded: int
    total_score: int
    used_hint: bool
    round_ready_to_save: bool
    is_tie_breaker: bool = False
    tie_breaker_resolved: bool = False


@dataclass(frozen=True)
class StandingsRowDTO:
    """Fila del podio final."""

    rank: int
    game_player_id: int
    player_name: str
    score: int
    hints_used: int
    won_tie_breaker: bool = False


@dataclass(frozen=True)
class GameStateDTO:
    """Fotografía completa del estado de una partida para la interfaz."""

    game_id: int
    mode: str
    play_style: str
    language: str
    end_mode: GameEndMode
    target: int | None
    phase: str  # "playing" | "round_complete" | "tie_breaker" | "finished"
    current_round: int
    saved_rounds: int
    limit_reached: bool
    participants: tuple[ParticipantDTO, ...]
    current_player: ParticipantDTO | None
    active_question: TurnQuestionDTO | None
    tie_round_no: int | None = None
    tie_category_code: str | None = None
    tie_difficulty: Difficulty | None = None
    standings: tuple[StandingsRowDTO, ...] = ()


@dataclass(frozen=True)
class SavedGameSummaryDTO:
    """Resumen compacto de una partida guardada en curso."""

    game_id: int
    mode: str
    current_round: int
    saved_rounds: int
    player_names: tuple[str, ...]