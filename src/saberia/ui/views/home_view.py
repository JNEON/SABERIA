"""Vista de inicio de SABERIA: estado de base de datos y partidas guardadas."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from saberia.application.dto import SavedGameSummaryDTO
from saberia.ui.components.widgets import build_card, make_border, make_button
from saberia.ui.theme import (
    BG_SUBTLE,
    BORDER_LIGHT,
    DANGER_BG,
    DANGER_COLOR,
    SUCCESS_BG,
    SUCCESS_COLOR,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)


def build_home_controls(
    *,
    connection_ok: bool,
    status_text: ft.Text,
    on_recheck_connection: Callable[..., None],
    on_new_game: Callable[[], None],
    active_games: list[SavedGameSummaryDTO],
    on_resume_game: Callable[[int], None],
) -> list[ft.Control]:
    """Construye los controles de la pantalla principal sin contenedores expandidos."""
    full_ui = hasattr(ft, "Container") and hasattr(ft, "Column") and hasattr(ft, "Row")
    recheck_btn = make_button(
        "Comprobar conexión",
        on_recheck_connection,
        primary=False,
    )

    if not full_ui:
        return [
            ft.Text("SABERIA", size=32, weight=ft.FontWeight.BOLD),
            status_text,
            recheck_btn,
        ]

    status_text.color = SUCCESS_COLOR if connection_ok else DANGER_COLOR
    status_text.size = 14

    header = ft.Row(
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.BASELINE,
        controls=[
            ft.Text("SABERIA", size=30, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ft.Text(
                "· JNEON",
                size=13,
                weight=ft.FontWeight.W_500,
                color=TEXT_SECONDARY,
            ),
        ],
    )

    db_actions: list[ft.Control] = [recheck_btn]
    if connection_ok:
        db_actions.append(
            make_button(
                "Nueva partida",
                lambda _e: on_new_game(),
                primary=True,
            )
        )

    db_card = build_card(
        ft.Column(
            spacing=12,
            tight=True,
            controls=[
                ft.Text(
                    "Estado de la base de datos",
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                status_text,
                ft.Row(wrap=True, spacing=10, controls=db_actions),
            ],
        ),
        bgcolor=SUCCESS_BG if connection_ok else DANGER_BG,
        padding=18,
    )

    saved_items: list[ft.Control] = []
    if not active_games:
        saved_items.append(
            ft.Text(
                "No hay partidas guardadas en curso.",
                size=14,
                color=TEXT_SECONDARY,
            )
        )
    else:
        for game in active_games:
            gid = game.game_id
            players_label = ", ".join(game.player_names) if game.player_names else "Sin jugadores"
            saved_items.append(
                ft.Container(
                    bgcolor=BG_SUBTLE,
                    border_radius=12,
                    padding=12,
                    border=make_border(1, BORDER_LIGHT),
                    content=ft.Row(
                        wrap=True,
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                spacing=2,
                                tight=True,
                                controls=[
                                    ft.Text(
                                        f"Partida #{gid} · Ronda {game.current_round} "
                                        f"(guardadas: {game.saved_rounds})",
                                        size=14,
                                        weight=ft.FontWeight.BOLD,
                                        color=TEXT_PRIMARY,
                                    ),
                                    ft.Text(
                                        f"Participantes: {players_label}",
                                        size=13,
                                        color=TEXT_SECONDARY,
                                    ),
                                ],
                            ),
                            make_button(
                                "Continuar",
                                lambda _e, target_id=gid: on_resume_game(target_id),
                                primary=True,
                            ),
                        ],
                    ),
                )
            )

    saved_card = build_card(
        ft.Column(
            spacing=12,
            tight=True,
            controls=[
                ft.Text(
                    "Continuar partida guardada",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "Retoma una sesión en curso desde la ronda guardada.",
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                *saved_items,
            ],
        ),
        padding=18,
    )

    return [header, db_card, saved_card]