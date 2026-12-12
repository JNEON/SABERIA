"""Coordinación de turnos, rondas y finalización de partidas."""

from saberia.domain.entities import GameSession


class TurnManager:
    """Orquesta el avance de participantes y el cierre de rondas."""

    def get_current_player_id(self, game: GameSession) -> str:
        self._ensure_active(game)
        return game.current_player_id

    def complete_turn(self, game: GameSession, player_id: str) -> bool:
        """Marca el turno como completado y devuelve si la ronda está lista."""
        self._ensure_active(game)
        game.register_completed_turn(player_id)
        return game.is_round_ready_to_save

    def save_round(self, game: GameSession) -> bool:
        """Guarda lógicamente la ronda y devuelve si se alcanzó el límite.

        La persistencia física en MariaDB se implementará en el repositorio
        de partidas; este método actualiza el estado de dominio.
        """
        self._ensure_active(game)
        game.save_round()
        return game.limit_reached

    def finish_game(self, game: GameSession) -> None:
        """Finaliza manualmente una partida, incluso si la ronda está abierta."""
        self._ensure_active(game)
        game.finish()

    @staticmethod
    def _ensure_active(game: GameSession) -> None:
        if game.is_finished:
            raise ValueError("La partida ya finalizó.")
