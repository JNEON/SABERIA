"""Modalidad Ruleta MVP: selección visual de categoría académica."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

from saberia.application.dto import CategoryDTO


@dataclass(frozen=True)
class RouletteSpinResult:
    """Resultado de un giro de ruleta."""

    selected_category: CategoryDTO
    selected_index: int
    sequence_indices: tuple[int, ...]


class RouletteWheel:
    """Gestiona los sectores de categorías y el giro aleatorio de la ruleta."""

    def __init__(
        self,
        categories: Sequence[CategoryDTO],
        *,
        rng_seed: int | None = None,
    ) -> None:
        if not categories:
            raise ValueError("La ruleta requiere al menos una categoría disponible.")
        self._categories = tuple(categories)
        self._rng = random.Random(rng_seed)

    @property
    def categories(self) -> tuple[CategoryDTO, ...]:
        return self._categories

    def spin(self, *, full_turns: int = 2) -> RouletteSpinResult:
        """Sortea una categoría y genera la secuencia de pasos para animación."""
        total = len(self._categories)
        selected_index = self._rng.randrange(total)
        steps = max(1, full_turns) * total + selected_index + 1
        sequence = tuple(step % total for step in range(steps))
        return RouletteSpinResult(
            selected_category=self._categories[selected_index],
            selected_index=selected_index,
            sequence_indices=sequence,
        )