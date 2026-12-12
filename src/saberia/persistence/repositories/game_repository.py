"""Persistencia de partidas, rondas, turnos y resultados de SABERIA."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from saberia.persistence.models.games import Game, GamePlayer, GameTurn, Player


class GameRepository:
    """Operaciones transaccionales de persistencia para partidas."""

    _VALID_OUTCOMES = {"correct", "incorrect", "skipped", "timed_out"}

    def create_game(
        self,
        session: Session,
        *,
        mode: str,
        play_style: str,
        language: str,
        rng_seed: int,
        config: dict[str, Any],
        players: Sequence[dict[str, Any]],
    ) -> Game:
        """Crea una partida y sus participantes dentro de la sesión recibida."""
        if not 2 <= len(players) <= 8:
            raise ValueError("Una partida debe tener entre 2 y 8 participantes.")

        game = Game(
            mode=mode,
            play_style=play_style,
            language=language,
            rng_seed=rng_seed,
            config_json=dict(config),
            status="in_progress",
        )
        session.add(game)
        session.flush()

        for seat, player_data in enumerate(players, start=1):
            player = Player(
                display_name=player_data["display_name"].strip(),
                age_band=player_data["age_band"],
            )
            if not player.display_name:
                raise ValueError("El nombre del participante es obligatorio.")
            session.add(player)
            session.flush()

            session.add(
                GamePlayer(
                    game_id=game.id,
                    player_id=player.id,
                    seat=seat,
                    age_band=player_data["age_band"],
                    difficulty=player_data["difficulty"],
                    timer_seconds=player_data["timer_seconds"],
                )
            )

        session.flush()
        return game

    def get_game(
        self,
        session: Session,
        *,
        game_id: int,
    ) -> Game | None:
        """Carga una partida con participantes y turnos ordenados."""
        statement = (
            select(Game)
            .options(
                selectinload(Game.game_players).selectinload(GamePlayer.player),
                selectinload(Game.game_players).selectinload(GamePlayer.turns),
            )
            .where(Game.id == game_id)
        )
        return session.scalar(statement)

    def list_in_progress_games(
        self,
        session: Session,
    ) -> list[Game]:
        """Lista partidas activas ordenadas de la más reciente a la más antigua."""
        statement = (
            select(Game)
            .options(
                selectinload(Game.game_players).selectinload(GamePlayer.player),
            )
            .where(Game.status == "in_progress")
            .order_by(Game.started_at.desc(), Game.id.desc())
        )
        return list(session.scalars(statement).unique().all())

    def register_turn(
        self,
        session: Session,
        *,
        game_id: int,
        game_player_id: int,
        turn_no: int,
        round_no: int,
        question_id: int,
        selected_option_id: int | None,
        outcome: str,
        points_awarded: int,
        response_ms: int | None,
        hint_used: bool = False,
        hint_removed: list[int] | None = None,
        context: dict[str, Any] | None = None,
    ) -> GameTurn:
        """Guarda una respuesta individual, asociada a su ronda."""
        game = session.get(Game, game_id)
        if game is None:
            raise ValueError("La partida indicada no existe.")
        if game.status != "in_progress":
            raise ValueError("No se pueden registrar turnos en una partida cerrada.")
        if outcome not in self._VALID_OUTCOMES:
            raise ValueError("El resultado del turno no es válido.")

        is_tie_breaker = bool((context or {}).get("tie_breaker"))
        expected_points = 0 if is_tie_breaker else (1 if outcome == "correct" else 0)
        if points_awarded != expected_points:
            raise ValueError("La puntuación no coincide con el resultado.")

        if turn_no < 1 or round_no < 1:
            raise ValueError("El turno y la ronda deben ser mayores que cero.")
        if outcome in {"skipped", "timed_out"} and selected_option_id is not None:
            raise ValueError("Una respuesta omitida o agotada no tiene opción elegida.")
        if outcome in {"correct", "incorrect"} and selected_option_id is None:
            raise ValueError("Debe registrarse la opción seleccionada.")

        participant = session.scalar(
            select(GamePlayer).where(
                GamePlayer.id == game_player_id,
                GamePlayer.game_id == game_id,
            )
        )
        if participant is None:
            raise ValueError("El participante no pertenece a esta partida.")

        turn = GameTurn(
            game_id=game_id,
            game_player_id=game_player_id,
            turn_no=turn_no,
            round_no=round_no,
            question_id=question_id,
            selected_option_id=selected_option_id,
            outcome=outcome,
            points_awarded=points_awarded,
            response_ms=response_ms,
            hint_used=hint_used,
            hint_removed_json={"option_ids": hint_removed} if hint_removed else None,
            context_json=context,
        )
        session.add(turn)
        session.flush()
        return turn

    def save_round(
        self,
        session: Session,
        *,
        game_id: int,
        round_no: int,
    ) -> bool:
        """Confirma lógicamente una ronda completa en config_json."""
        game = session.get(Game, game_id)
        if game is None:
            raise ValueError("La partida indicada no existe.")
        if game.status != "in_progress":
            raise ValueError("La partida ya está cerrada.")
        if round_no < 1:
            raise ValueError("El número de ronda debe ser positivo.")

        config = dict(game.config_json or {})
        progress = dict(config.get("progress", {}))
        saved_rounds = list(progress.get("saved_rounds", []))
        if round_no in saved_rounds:
            raise ValueError("Esta ronda ya fue guardada.")

        expected_players = len(game.game_players)
        completed_players = session.scalar(
            select(func.count(func.distinct(GameTurn.game_player_id))).where(
                GameTurn.game_id == game_id,
                GameTurn.round_no == round_no,
            )
        ) or 0
        if expected_players == 0 or completed_players != expected_players:
            raise ValueError("Todos los participantes deben completar la ronda.")

        saved_rounds.append(round_no)
        saved_rounds.sort()
        progress["saved_rounds"] = saved_rounds
        progress["current_round"] = round_no + 1
        config["progress"] = progress
        game.config_json = config
        session.flush()

        end_mode = config.get("end_mode", "free")
        target = config.get("target")
        if end_mode == "rounds" and target is not None:
            return len(saved_rounds) >= int(target)
        if end_mode == "questions_per_player" and target is not None:
            counts = session.execute(
                select(
                    GameTurn.game_player_id,
                    func.count(GameTurn.id),
                )
                .where(GameTurn.game_id == game_id)
                .group_by(GameTurn.game_player_id)
            ).all()
            return bool(counts) and all(int(count) >= int(target) for _, count in counts)
        return False

    def finish_game(
        self,
        session: Session,
        *,
        game_id: int,
    ) -> list[dict[str, Any]]:
        """Cierra la partida y conserva el puntaje final de cada jugador."""
        game = session.get(Game, game_id)
        if game is None:
            raise ValueError("La partida indicada no existe.")
        if game.status != "in_progress":
            raise ValueError("La partida ya está cerrada.")

        summaries = self.get_game_summary(session, game_id=game_id)
        scores = {item["game_player_id"]: item["score"] for item in summaries}
        for participant in game.game_players:
            participant.final_score = scores.get(participant.id, 0)

        game.status = "finished"
        game.ended_at = datetime.now(timezone.utc)
        session.flush()
        return summaries

    def get_game_summary(
        self,
        session: Session,
        *,
        game_id: int,
    ) -> list[dict[str, Any]]:
        """Devuelve estadísticas por participante, incluidos quienes no jugaron."""
        correct = func.coalesce(
            func.sum(case((GameTurn.outcome == "correct", 1), else_=0)), 0
        )
        incorrect = func.coalesce(
            func.sum(case((GameTurn.outcome == "incorrect", 1), else_=0)), 0
        )
        skipped = func.coalesce(
            func.sum(case((GameTurn.outcome == "skipped", 1), else_=0)), 0
        )
        timed_out = func.coalesce(
            func.sum(case((GameTurn.outcome == "timed_out", 1), else_=0)), 0
        )
        hints = func.coalesce(
            func.sum(case((GameTurn.hint_used.is_(True), 1), else_=0)), 0
        )
        score = func.coalesce(func.sum(GameTurn.points_awarded), 0)

        rows = session.execute(
            select(
                GamePlayer.id,
                Player.display_name,
                score,
                correct,
                incorrect,
                skipped,
                timed_out,
                hints,
            )
            .join(Player, Player.id == GamePlayer.player_id)
            .outerjoin(
                GameTurn,
                (GameTurn.game_id == GamePlayer.game_id)
                & (GameTurn.game_player_id == GamePlayer.id),
            )
            .where(GamePlayer.game_id == game_id)
            .group_by(GamePlayer.id, GamePlayer.seat, Player.display_name)
            .order_by(GamePlayer.seat)
        ).all()

        return [
            {
                "game_player_id": int(row[0]),
                "player_name": row[1],
                "score": int(row[2]),
                "correct_answers": int(row[3]),
                "incorrect_answers": int(row[4]),
                "skipped_answers": int(row[5]),
                "timed_out_answers": int(row[6]),
                "hints_used": int(row[7]),
            }
            for row in rows
        ]