"""Configuración de duración y cierre de una partida."""

from dataclasses import dataclass

from saberia.domain.enums import GameEndMode


@dataclass(frozen=True)
class GameConfig:
    """Define cómo se controla la duración de una partida.

    Para ROUNDS, target indica el número de rondas completas.
    Para QUESTIONS_PER_PLAYER, target indica las preguntas por jugador.
    Para FREE, target debe ser None y la partida termina manualmente.
    """

    end_mode: GameEndMode = GameEndMode.FREE
    target: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.end_mode, GameEndMode):
            raise ValueError("La modalidad de cierre no es válida.")

        if self.end_mode == GameEndMode.FREE:
            if self.target is not None:
                raise ValueError("La modalidad libre no debe definir un límite.")
        elif (
            isinstance(self.target, bool)
            or not isinstance(self.target, int)
            or self.target < 1
        ):
            raise ValueError("El límite debe ser un entero mayor que cero.")
