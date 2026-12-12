"""Vista de resultados finales y podio de SABERIA."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from saberia.application.dto import GameStateDTO
from saberia.ui.components.widgets import build_card, build_header, make_border, make_button
from saberia.ui.theme import (
    BG_SUBTLE,
    BORDER_LIGHT,
    BRAND_PRIMARY,
    SUCCESS_BG,
    SUCCESS_COLOR,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def build_results_view(
    *,
    state: GameStateDTO,
    on_back_home: Callable[[], None],
) -> ft.Control:
    """Construye el podio final de la partida."""
    ranked = sorted(
        state.participants,
        key=lambda p: (
            getattr(p, "final_rank", None) or getattr(p, "rank", None) or 999,
            -p.score,
            p.hints_used,
        ),
    )

    rows: list[ft.Control] = []
    for idx, player in enumerate(ranked, start=1):
        rank = getattr(player, "final_rank", None) or getattr(player, "rank", None) or idx
        is_winner = rank == 1
        rows.append(
            ft.Container(
                bgcolor=SUCCESS_BG if is_winner else BG_SUBTLE,
                border_radius=12,
                padding=14,
                border=make_border(
                    2 if is_winner else 1,
                    BRAND_PRIMARY if is_winner else BORDER_LIGHT,
                ),
                content=ft.Row(
                    wrap=True,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(
                            spacing=2,
                            tight=True,
                            controls=[
                                ft.Text(
                                    f"#{rank} · {player.name} ({player.age_group.label})",
                                    size=16,
                                    weight=ft.FontWeight.BOLD,
                                    color=SUCCESS_COLOR if is_winner else TEXT_PRIMARY,
                                ),
                                ft.Text(
                                    f"Pistas usadas: {player.hints_used}",
                                    size=13,
                                    color=TEXT_SECONDARY,
                                ),
                            ],
                        ),
                        ft.Text(
                            f"{player.score} pts",
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                    ],
                ),
            )
        )

    return build_card(
        ft.Column(
            spacing=16,
            tight=True,
            controls=[
                build_header(
                    "Resultados finales",
                    f"Partida #{state.game_id} · Rondas jugadas: {state.current_round}",
                ),
                *rows,
                make_button(
                    "Volver al inicio",
                    lambda _e: on_back_home(),
                    primary=True,
                ),
            ],
        )
    )