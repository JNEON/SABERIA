from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from saberia.application.dto import (
    CategoryDTO,
    GameStateDTO,
    ParticipantDTO,
    PlayerSetupDTO,
    QuestionOptionViewDTO,
    SavedGameSummaryDTO,
    StandingsRowDTO,
    TurnOutcomeDTO,
    TurnQuestionDTO,
)
from saberia.domain.entities import AnswerRecord, GameSession, Player, Question
from saberia.domain.enums import AgeGroup, AnswerStatus, Difficulty, GameEndMode
from saberia.domain.game_config import GameConfig
from saberia.domain.rules import is_hint_available, select_hint_removed_options
from saberia.engine.answer_processor import AnswerProcessor
from saberia.engine.game_question_manager import GameQuestionManager
from saberia.engine.score_manager import ScoreManager
from saberia.engine.tie_breaker import (
    TieBreakerSession,
    build_final_standings,
    find_first_place_tie,
)
from saberia.engine.turn_manager import TurnManager
from saberia.persistence.database import session_scope
from saberia.persistence.models.games import GameTurn
from saberia.persistence.repositories.game_repository import GameRepository
from saberia.persistence.repositories.question_repository import QuestionRepository

_VALID_TIMERS = {10, 15, 20, 30, 45}
_OUTCOME_TO_DB = {
    AnswerStatus.CORRECT: "correct",
    AnswerStatus.INCORRECT: "incorrect",
    AnswerStatus.SKIPPED: "skipped",
    AnswerStatus.TIMEOUT: "timed_out",
}
_DB_TO_OUTCOME = {value: key for key, value in _OUTCOME_TO_DB.items()}


@dataclass
class _ParticipantRuntime:
    game_player_id: int
    seat: int
    domain_player: Player
    difficulty: Difficulty
    timer_seconds: int


@dataclass
class _ActiveTurnRuntime:
    game_player_id: int
    question: Question
    turn_no: int
    round_no: int
    hint_used: bool = False
    removed_option_ids: tuple[str, ...] = ()
    is_tie_breaker: bool = False
    tie_round_no: int | None = None
    tie_category_code: str | None = None


class GameService:
    """Punto de entrada único de la capa de aplicación para jugar partidas."""

    def __init__(
        self,
        session_factory: Any,
        *,
        game_repository: GameRepository | None = None,
        question_manager: GameQuestionManager | None = None,
        answer_processor: AnswerProcessor | None = None,
        turn_manager: TurnManager | None = None,
        scope_provider: Callable[[Any], AbstractContextManager[Session]] = session_scope,
    ) -> None:
        self._session_factory = session_factory
        self._game_repo = game_repository or GameRepository()
        self._question_manager = question_manager or GameQuestionManager()
        self._answer_processor = answer_processor or AnswerProcessor()
        self._turn_manager = turn_manager or TurnManager()
        self._scope_provider = scope_provider

        self._game_id: int | None = None
        self._mode: str = "roulette"
        self._play_style: str = "competitive"
        self._language: str = "es"
        self._rng: random.Random = random.Random()
        self._session: GameSession | None = None
        self._score_manager: ScoreManager | None = None
        self._participants: dict[str, _ParticipantRuntime] = {}
        self._ordered_ids: tuple[str, ...] = ()
        self._turn_counter: int = 0
        self._active_turn: _ActiveTurnRuntime | None = None
        self._tie_breaker: TieBreakerSession | None = None
        self._final_standings: tuple[StandingsRowDTO, ...] = ()

    def list_available_categories(self, *, language: str = "es") -> list[CategoryDTO]:
        """Devuelve categorías con preguntas publicadas disponibles."""
        with self._scope_provider(self._session_factory) as db:
            categories = QuestionRepository.list_published_categories(
                db,
                language=language,
            )
            return [CategoryDTO(code=cat.code, name=cat.name) for cat in categories]

    def list_active_games(self) -> list[SavedGameSummaryDTO]:
        """Lista partidas en progreso almacenadas en la base de datos."""
        with self._scope_provider(self._session_factory) as db:
            games = self._game_repo.list_in_progress_games(db)
            summaries: list[SavedGameSummaryDTO] = []
            for game in games:
                progress = dict((game.config_json or {}).get("progress", {}))
                saved_rounds = len(progress.get("saved_rounds", []))
                current_round = int(progress.get("current_round", saved_rounds + 1))
                names = tuple(gp.player.display_name for gp in game.game_players)
                summaries.append(
                    SavedGameSummaryDTO(
                        game_id=int(game.id),
                        mode=game.mode,
                        current_round=current_round,
                        saved_rounds=saved_rounds,
                        player_names=names,
                    )
                )
            return summaries

    def start_game(
        self,
        players: Sequence[PlayerSetupDTO],
        *,
        mode: str = "roulette",
        play_style: str = "competitive",
        language: str = "es",
        end_mode: GameEndMode = GameEndMode.FREE,
        target: int | None = None,
        rng_seed: int | None = None,
    ) -> GameStateDTO:
        """Crea y persiste una nueva partida en MariaDB e inicia el estado en memoria."""
        if mode not in {"roulette", "board"}:
            raise ValueError("La modalidad debe ser 'roulette' o 'board'.")
        if play_style != "competitive":
            raise ValueError("Solo la modalidad competitiva está habilitada en esta versión.")
        if not 2 <= len(players) <= 8:
            raise ValueError("Una partida requiere entre 2 y 8 participantes.")

        config = GameConfig(end_mode=end_mode, target=target)
        seed = rng_seed if rng_seed is not None else random.SystemRandom().randint(1, 2**31 - 1)

        player_payloads: list[dict[str, Any]] = []
        validated_players: list[tuple[PlayerSetupDTO, AgeGroup]] = []
        for item in players:
            if item.timer_seconds not in _VALID_TIMERS:
                raise ValueError("El temporizador debe ser 10, 15, 20, 30 o 45 segundos.")
            age_group = AgeGroup.from_age(item.age)
            cleaned_name = item.name.strip()
            if not cleaned_name:
                raise ValueError("El nombre de cada participante es obligatorio.")
            validated_players.append((item, age_group))
            player_payloads.append(
                {
                    "display_name": cleaned_name,
                    "age_band": age_group.label,
                    "difficulty": item.difficulty.value,
                    "timer_seconds": item.timer_seconds,
                }
            )

        db_config = {
            "end_mode": config.end_mode.value,
            "target": config.target,
            "player_ages": [item.age for item, _ in validated_players],
            "progress": {"saved_rounds": [], "current_round": 1},
        }

        with self._scope_provider(self._session_factory) as db:
            game = self._game_repo.create_game(
                db,
                mode=mode,
                play_style=play_style,
                language=language,
                rng_seed=seed,
                config=db_config,
                players=player_payloads,
            )
            game_id = int(game.id)
            ordered_gps = sorted(game.game_players, key=lambda gp: gp.seat)

            runtimes: dict[str, _ParticipantRuntime] = {}
            ordered_ids: list[str] = []
            for gp, (setup, _) in zip(ordered_gps, validated_players, strict=True):
                pid = str(gp.id)
                ordered_ids.append(pid)
                runtimes[pid] = _ParticipantRuntime(
                    game_player_id=int(gp.id),
                    seat=int(gp.seat),
                    domain_player=Player(
                        player_id=pid,
                        name=setup.name.strip(),
                        age=setup.age,
                    ),
                    difficulty=setup.difficulty,
                    timer_seconds=setup.timer_seconds,
                )

        self._game_id = game_id
        self._mode = mode
        self._play_style = play_style
        self._language = language
        self._rng = random.Random(seed)
        self._ordered_ids = tuple(ordered_ids)
        self._participants = runtimes
        self._session = GameSession(
            session_id=str(game_id),
            player_ids=self._ordered_ids,
            config=config,
        )
        self._score_manager = ScoreManager(self._ordered_ids)
        self._turn_counter = 0
        self._active_turn = None
        self._tie_breaker = None
        self._final_standings = ()

        return self.get_state()

    def resume_game(self, game_id: int) -> GameStateDTO:
        """Reconstruye en memoria una partida guardada previamente en MariaDB."""
        with self._scope_provider(self._session_factory) as db:
            game = self._game_repo.get_game(db, game_id=game_id)
            if game is None:
                raise ValueError("La partida solicitada no existe.")
            if game.status != "in_progress":
                raise ValueError("Solo se pueden reanudar partidas en curso.")

            raw_config = dict(game.config_json or {})
            end_mode = GameEndMode(raw_config.get("end_mode", "free"))
            target = raw_config.get("target")
            config = GameConfig(
                end_mode=end_mode,
                target=int(target) if target is not None else None,
            )
            progress = dict(raw_config.get("progress", {}))
            saved_rounds_list = [int(r) for r in progress.get("saved_rounds", [])]
            current_round = int(progress.get("current_round", len(saved_rounds_list) + 1))
            stored_ages = list(raw_config.get("player_ages", []))

            ordered_gps = sorted(game.game_players, key=lambda gp: gp.seat)
            runtimes: dict[str, _ParticipantRuntime] = {}
            ordered_ids: list[str] = []
            all_turns: list[GameTurn] = []

            for idx, gp in enumerate(ordered_gps):
                pid = str(gp.id)
                ordered_ids.append(pid)
                age_group = _age_group_from_label(gp.age_band)
                resolved_age = (
                    int(stored_ages[idx]) if idx < len(stored_ages) else age_group.min_age
                )
                runtimes[pid] = _ParticipantRuntime(
                    game_player_id=int(gp.id),
                    seat=int(gp.seat),
                    domain_player=Player(
                        player_id=pid,
                        name=gp.player.display_name,
                        age=resolved_age,
                    ),
                    difficulty=Difficulty(int(gp.difficulty)),
                    timer_seconds=int(gp.timer_seconds),
                )
                all_turns.extend(gp.turns)

            all_turns.sort(key=lambda t: t.turn_no)
            asked_ids = {str(t.question_id) for t in all_turns}
            score_manager = ScoreManager(tuple(ordered_ids))
            answered_counts = {pid: 0 for pid in ordered_ids}
            completed_in_current: set[str] = set()

            for turn in all_turns:
                ctx = dict(turn.context_json or {})
                if ctx.get("tie_breaker"):
                    continue
                pid = str(turn.game_player_id)
                answered_counts[pid] += 1
                if int(turn.round_no) == current_round:
                    completed_in_current.add(pid)
                score_manager.register_answer(
                    AnswerRecord(
                        player_id=pid,
                        question_id=str(turn.question_id),
                        status=_DB_TO_OUTCOME[turn.outcome],
                        selected_option_id=(
                            str(turn.selected_option_id)
                            if turn.selected_option_id is not None
                            else None
                        ),
                        elapsed_seconds=(turn.response_ms or 0) / 1000.0,
                        used_hint=bool(turn.hint_used),
                    )
                )

            next_index = 0
            for idx, pid in enumerate(ordered_ids):
                if pid not in completed_in_current:
                    next_index = idx
                    break

            session = GameSession(
                session_id=str(game.id),
                player_ids=tuple(ordered_ids),
                config=config,
                started_at=game.started_at,
                asked_question_ids=asked_ids,
                current_round=current_round,
                current_player_index=next_index,
                completed_player_ids=completed_in_current,
                saved_rounds=len(saved_rounds_list),
                questions_answered_by_player=answered_counts,
            )

            self._game_id = int(game.id)
            self._mode = game.mode
            self._play_style = game.play_style
            self._language = game.language
            self._rng = random.Random(int(game.rng_seed) + len(all_turns))
            self._ordered_ids = tuple(ordered_ids)
            self._participants = runtimes
            self._session = session
            self._score_manager = score_manager
            self._turn_counter = max((int(t.turn_no) for t in all_turns), default=0)
            self._active_turn = None
            self._tie_breaker = None
            self._final_standings = ()

        return self.get_state()

    def draw_question_for_current_turn(
        self,
        *,
        category_code: str | None = None,
    ) -> TurnQuestionDTO:
        """Selecciona una pregunta para el jugador actual (o en muerte súbita)."""
        session = self._require_session()
        if self._active_turn is not None:
            return self._build_turn_question_dto(self._active_turn)

        if self._tie_breaker is not None:
            return self._draw_tie_breaker_question()

        if session.is_round_ready_to_save:
            raise ValueError("La ronda está completa; guárdala antes de continuar.")

        current_pid = self._turn_manager.get_current_player_id(session)
        runtime = self._participants[current_pid]

        with self._scope_provider(self._session_factory) as db:
            question = self._question_manager.get_next_question(
                db,
                session,
                age=runtime.domain_player.age,
                language=self._language,
                category_code=category_code,
                difficulty=runtime.difficulty,
                rng=self._rng,
            )
            if question is None and category_code is not None:
                question = self._question_manager.get_next_question(
                    db,
                    session,
                    age=runtime.domain_player.age,
                    language=self._language,
                    category_code=None,
                    difficulty=runtime.difficulty,
                    rng=self._rng,
                )
            if question is None:
                question = self._question_manager.get_next_question(
                    db,
                    session,
                    age=runtime.domain_player.age,
                    language=self._language,
                    category_code=None,
                    difficulty=None,
                    rng=self._rng,
                )

        if question is None:
            raise ValueError("No hay preguntas disponibles compatibles con este participante.")

        self._active_turn = _ActiveTurnRuntime(
            game_player_id=runtime.game_player_id,
            question=question,
            turn_no=self._turn_counter + 1,
            round_no=session.current_round,
            is_tie_breaker=False,
        )
        return self._build_turn_question_dto(self._active_turn)

    def request_hint(self) -> TurnQuestionDTO:
        """Aplica la pista en la pregunta activa descartando opciones incorrectas."""
        if self._active_turn is None:
            raise ValueError("No hay una pregunta activa en este turno.")
        if self._active_turn.is_tie_breaker:
            raise ValueError("No se permiten pistas durante la muerte súbita.")
        if self._active_turn.hint_used:
            return self._build_turn_question_dto(self._active_turn)

        removed = select_hint_removed_options(
            self._active_turn.question,
            rng=self._rng,
        )
        self._active_turn.hint_used = True
        self._active_turn.removed_option_ids = removed
        return self._build_turn_question_dto(self._active_turn)

    def submit_answer(
        self,
        selected_option_id: str,
        *,
        elapsed_seconds: float,
    ) -> TurnOutcomeDTO:
        """Registra la respuesta elegida por el participante activo."""
        active = self._require_active_turn()
        if selected_option_id in active.removed_option_ids:
            raise ValueError("No se puede elegir una opción descartada por la pista.")

        runtime = self._participants[str(active.game_player_id)]
        record = self._answer_processor.process_selection(
            runtime.domain_player,
            active.question,
            selected_option_id,
            elapsed_seconds,
            used_hint=active.hint_used,
        )
        return self._finalize_turn(active, record)

    def skip_turn(self, *, elapsed_seconds: float) -> TurnOutcomeDTO:
        """Registra la omisión de la pregunta activa."""
        active = self._require_active_turn()
        runtime = self._participants[str(active.game_player_id)]
        record = self._answer_processor.process_skip(
            runtime.domain_player,
            active.question,
            elapsed_seconds,
        )
        return self._finalize_turn(active, record)

    def timeout_turn(self, *, elapsed_seconds: float) -> TurnOutcomeDTO:
        """Registra el vencimiento del tiempo de respuesta en la pregunta activa."""
        active = self._require_active_turn()
        runtime = self._participants[str(active.game_player_id)]
        record = self._answer_processor.process_timeout(
            runtime.domain_player,
            active.question,
            elapsed_seconds,
        )
        return self._finalize_turn(active, record)

    def save_round(self) -> GameStateDTO:
        """Persiste el cierre de la ronda actual sin finalizar la partida."""
        session = self._require_session()
        if self._game_id is None:
            raise ValueError("No hay una partida activa.")
        if self._active_turn is not None:
            raise ValueError("Completa el turno activo antes de guardar la ronda.")
        if self._tie_breaker is not None:
            raise ValueError("No se pueden guardar rondas durante la muerte súbita.")

        round_to_save = session.current_round
        with self._scope_provider(self._session_factory) as db:
            self._game_repo.save_round(
                db,
                game_id=self._game_id,
                round_no=round_to_save,
            )

        self._turn_manager.save_round(session)
        return self.get_state()

    def finish_game(self) -> GameStateDTO:
        """Cierra la partida o activa muerte súbita si existe empate en primer lugar."""
        session = self._require_session()
        score_manager = self._require_score_manager()
        if self._game_id is None:
            raise ValueError("No hay una partida activa.")
        if self._active_turn is not None:
            raise ValueError("Completa el turno activo antes de finalizar la partida.")

        if self._tie_breaker is not None and not self._tie_breaker.is_resolved:
            return self.get_state()

        summaries = [
            score_manager.get_player_summary(pid) for pid in self._ordered_ids
        ]

        if self._tie_breaker is None:
            tied_ids = find_first_place_tie(summaries)
            if tied_ids:
                categories = self.list_available_categories(language=self._language)
                cat_codes = tuple(c.code for c in categories) or ("GENERAL",)
                self._tie_breaker = TieBreakerSession(
                    contender_ids=tied_ids,
                    available_categories=cat_codes,
                    rng_seed=self._rng.randint(1, 2**31 - 1),
                )
                return self.get_state()

        winner_id = self._tie_breaker.winner_id if self._tie_breaker else None
        standings = build_final_standings(
            summaries,
            tie_breaker_winner_id=winner_id,
        )

        with self._scope_provider(self._session_factory) as db:
            self._game_repo.finish_game(db, game_id=self._game_id)

        self._turn_manager.finish_game(session)
        self._final_standings = tuple(
            StandingsRowDTO(
                rank=entry.rank,
                game_player_id=int(entry.player_id),
                player_name=self._participants[entry.player_id].domain_player.name,
                score=entry.score,
                hints_used=entry.hints_used,
                won_tie_breaker=entry.won_tie_breaker,
            )
            for entry in standings
        )
        return self.get_state()

    def get_state(self) -> GameStateDTO:
        """Devuelve el estado consolidado actual listo para renderizar en UI."""
        session = self._require_session()
        score_manager = self._require_score_manager()
        if self._game_id is None:
            raise ValueError("No hay una partida activa.")

        if session.is_finished:
            phase = "finished"
            current_pid = None
        elif self._tie_breaker is not None:
            phase = "tie_breaker"
            current_pid = self._tie_breaker.next_player_id
        elif session.is_round_ready_to_save:
            phase = "round_complete"
            current_pid = None
        else:
            phase = "playing"
            current_pid = session.current_player_id

        participants: list[ParticipantDTO] = []
        current_player_dto: ParticipantDTO | None = None
        for pid in self._ordered_ids:
            rt = self._participants[pid]
            summary = score_manager.get_player_summary(pid)
            dto = ParticipantDTO(
                game_player_id=rt.game_player_id,
                seat=rt.seat,
                name=rt.domain_player.name,
                age=rt.domain_player.age,
                age_group=rt.domain_player.age_group,
                difficulty=rt.difficulty,
                timer_seconds=rt.timer_seconds,
                score=summary.score,
                hints_used=summary.hints_used,
                completed_current_round=pid in session.completed_player_ids,
            )
            participants.append(dto)
            if pid == current_pid:
                current_player_dto = dto

        criteria = self._tie_breaker.current_criteria if self._tie_breaker else None

        return GameStateDTO(
            game_id=self._game_id,
            mode=self._mode,
            play_style=self._play_style,
            language=self._language,
            end_mode=session.config.end_mode,
            target=session.config.target,
            phase=phase,
            current_round=session.current_round,
            saved_rounds=session.saved_rounds,
            limit_reached=session.limit_reached,
            participants=tuple(participants),
            current_player=current_player_dto,
            active_question=(
                self._build_turn_question_dto(self._active_turn)
                if self._active_turn
                else None
            ),
            tie_round_no=criteria.round_no if criteria else None,
            tie_category_code=criteria.category_code if criteria else None,
            tie_difficulty=criteria.difficulty if criteria else None,
            standings=self._final_standings,
        )

    def _draw_tie_breaker_question(self) -> TurnQuestionDTO:
        session = self._require_session()
        tb = self._tie_breaker
        if tb is None or tb.next_player_id is None or tb.current_criteria is None:
            raise ValueError("No hay turnos pendientes en la muerte súbita.")

        runtime = self._participants[tb.next_player_id]
        question: Question | None = None

        with self._scope_provider(self._session_factory) as db:
            for _attempt in range(6):
                criteria = tb.current_criteria
                question = self._question_manager.get_next_question(
                    db,
                    session,
                    age=runtime.domain_player.age,
                    language=self._language,
                    category_code=criteria.category_code,
                    difficulty=criteria.difficulty,
                    rng=self._rng,
                )
                if question is not None or tb.pending_player_ids != tuple(tb.active_contender_ids):
                    break
                tb.reroll_criteria()

            if question is None:
                question = self._question_manager.get_next_question(
                    db,
                    session,
                    age=runtime.domain_player.age,
                    language=self._language,
                    category_code=tb.current_criteria.category_code,
                    difficulty=None,
                    rng=self._rng,
                )
            if question is None:
                question = self._question_manager.get_next_question(
                    db,
                    session,
                    age=runtime.domain_player.age,
                    language=self._language,
                    category_code=None,
                    difficulty=None,
                    rng=self._rng,
                )

        if question is None:
            raise ValueError("No hay preguntas disponibles para completar el desempate.")

        self._active_turn = _ActiveTurnRuntime(
            game_player_id=runtime.game_player_id,
            question=question,
            turn_no=self._turn_counter + 1,
            round_no=session.current_round,
            is_tie_breaker=True,
            tie_round_no=tb.current_criteria.round_no,
            tie_category_code=tb.current_criteria.category_code,
        )
        return self._build_turn_question_dto(self._active_turn)

    def _finalize_turn(
        self,
        active: _ActiveTurnRuntime,
        record: AnswerRecord,
    ) -> TurnOutcomeDTO:
        session = self._require_session()
        score_manager = self._require_score_manager()
        if self._game_id is None:
            raise ValueError("No hay una partida activa.")

        points = 0 if active.is_tie_breaker else (1 if record.status == AnswerStatus.CORRECT else 0)
        removed_ints = (
            [int(opt_id) for opt_id in active.removed_option_ids]
            if active.removed_option_ids
            else None
        )
        context = (
            {
                "tie_breaker": True,
                "tie_round": active.tie_round_no,
                "tie_category": active.tie_category_code,
            }
            if active.is_tie_breaker
            else None
        )

        with self._scope_provider(self._session_factory) as db:
            self._game_repo.register_turn(
                db,
                game_id=self._game_id,
                game_player_id=active.game_player_id,
                turn_no=active.turn_no,
                round_no=active.round_no,
                question_id=int(active.question.question_id),
                selected_option_id=(
                    int(record.selected_option_id)
                    if record.selected_option_id is not None
                    else None
                ),
                outcome=_OUTCOME_TO_DB[record.status],
                points_awarded=points,
                response_ms=int(round(record.elapsed_seconds * 1000)),
                hint_used=record.used_hint,
                hint_removed=removed_ints,
                context=context,
            )

        self._turn_counter = active.turn_no
        self._active_turn = None
        pid = str(active.game_player_id)
        runtime = self._participants[pid]

        if active.is_tie_breaker and self._tie_breaker is not None:
            resolved = self._tie_breaker.register_tie_break_answer(record)
            return TurnOutcomeDTO(
                game_player_id=active.game_player_id,
                player_name=runtime.domain_player.name,
                question_id=active.question.question_id,
                status=record.status,
                selected_option_id=record.selected_option_id,
                correct_option_id=active.question.correct_option_id,
                explanation=active.question.explanation,
                points_awarded=0,
                total_score=score_manager.get_score(pid),
                used_hint=False,
                round_ready_to_save=False,
                is_tie_breaker=True,
                tie_breaker_resolved=resolved,
            )

        score_manager.register_answer(record)
        round_ready = self._turn_manager.complete_turn(session, pid)
        return TurnOutcomeDTO(
            game_player_id=active.game_player_id,
            player_name=runtime.domain_player.name,
            question_id=active.question.question_id,
            status=record.status,
            selected_option_id=record.selected_option_id,
            correct_option_id=active.question.correct_option_id,
            explanation=active.question.explanation,
            points_awarded=points,
            total_score=score_manager.get_score(pid),
            used_hint=record.used_hint,
            round_ready_to_save=round_ready,
            is_tie_breaker=False,
            tie_breaker_resolved=False,
        )

    def _build_turn_question_dto(self, active: _ActiveTurnRuntime) -> TurnQuestionDTO:
        runtime = self._participants[str(active.game_player_id)]
        removed_set = set(active.removed_option_ids)
        options = tuple(
            QuestionOptionViewDTO(
                option_id=opt.option_id,
                text=opt.text,
                removed_by_hint=opt.option_id in removed_set,
            )
            for opt in active.question.options
        )
        can_hint = (
            not active.is_tie_breaker
            and not active.hint_used
            and is_hint_available(active.question)
        )
        return TurnQuestionDTO(
            game_id=self._game_id or 0,
            game_player_id=active.game_player_id,
            player_name=runtime.domain_player.name,
            age_group=runtime.domain_player.age_group,
            round_no=active.round_no,
            turn_no=active.turn_no,
            timer_seconds=runtime.timer_seconds,
            question_id=active.question.question_id,
            statement=active.question.statement,
            question_type=active.question.question_type,
            difficulty=active.question.difficulty,
            options=options,
            hint_available=can_hint,
            hint_used=active.hint_used,
            is_tie_breaker=active.is_tie_breaker,
            tie_round_no=active.tie_round_no,
            tie_category_code=active.tie_category_code,
        )

    def _require_session(self) -> GameSession:
        if self._session is None:
            raise ValueError("No hay una partida activa.")
        return self._session

    def _require_score_manager(self) -> ScoreManager:
        if self._score_manager is None:
            raise ValueError("No hay una partida activa.")
        return self._score_manager

    def _require_active_turn(self) -> _ActiveTurnRuntime:
        if self._active_turn is None:
            raise ValueError("No hay una pregunta activa en este turno.")
        return self._active_turn


def _age_group_from_label(label: str) -> AgeGroup:
    for group in AgeGroup:
        if group.label == label:
            return group
    raise ValueError(f"Rango de edad no reconocido: {label}")