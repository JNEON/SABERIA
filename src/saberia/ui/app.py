"""Punto de entrada de la interfaz gráfica Flet de SABERIA."""

from __future__ import annotations

import flet as ft

from saberia.application.dto import GameStateDTO, PlayerSetupDTO, SavedGameSummaryDTO
from saberia.application.game_service import GameService
from saberia.config.settings import Settings, SettingsError, load_settings
from saberia.domain.enums import GameEndMode
from saberia.persistence.database import (
    check_connection,
    create_engine_from_settings,
    create_session_factory,
)
from saberia.ui.theme import BG_CANVAS, DANGER_COLOR, TEXT_SECONDARY
from saberia.ui.views.game_view import GameViewController
from saberia.ui.views.home_view import build_home_controls
from saberia.ui.views.results_view import build_results_view
from saberia.ui.views.setup_view import SetupViewController

CHECKING_TEXT = "Comprobando conexión con MySQL…"


def firma_desarrollador() -> ft.Control:
    """Pie de página con descripción a la izquierda y firma del desarrollador a la derecha."""
    padding_cls = getattr(ft, "Padding", None)
    footer_padding = (
        padding_cls.only(top=12, bottom=6)
        if padding_cls is not None and hasattr(padding_cls, "only")
        else None
    )

    left_info = ft.Text(
        "Juego educativo familiar · Versión 0.1.0",
        size=12,
        color=TEXT_SECONDARY,
    )

    text_span_cls = getattr(ft, "TextSpan", None)
    text_style_cls = getattr(ft, "TextStyle", None)
    if text_span_cls is not None and text_style_cls is not None:
        right_signature = ft.Text(
            size=12,
            color=TEXT_SECONDARY,
            spans=[
                text_span_cls("Desarrollado por "),
                text_span_cls(
                    "JNEON",
                    url="https://github.com/JNEON/SABERIA",
                    style=text_style_cls(
                        color="#1D4ED8",
                        weight=ft.FontWeight.BOLD,
                    ),
                ),
            ],
        )
    else:
        right_signature = ft.Text("Desarrollado por JNEON", size=12, color=TEXT_SECONDARY)

    return ft.Container(
        padding=footer_padding,
        content=ft.Row(
            wrap=True,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[left_info, right_signature],
        ),
    )


def main(page: ft.Page) -> None:
    page.title = "SABERIA"
    full_ui = hasattr(ft, "Container") and hasattr(ft, "Column") and hasattr(ft, "Row")

    if full_ui:
        if hasattr(page, "bgcolor"):
            page.bgcolor = BG_CANVAS
        if hasattr(page, "scroll"):
            page.scroll = ft.ScrollMode.AUTO
        if hasattr(page, "padding"):
            page.padding = 20

    status = ft.Text(CHECKING_TEXT)
    global_error = ft.Text("", color=DANGER_COLOR, size=14)
    state_holder: dict[str, object] = {
        "connection_ok": False,
        "settings": None,
        "service": None,
        "active_games": [],
    }

    shell: ft.Container | None = None
    if full_ui:
        shell = ft.Container(
            content=ft.Column(
                spacing=16,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[status],
            ),
        )
        page.add(shell)

    def _set_page_controls(controls: list[ft.Control]) -> None:
        all_controls = [global_error, *controls] if global_error.value else list(controls)
        if shell is not None:
            all_controls.append(firma_desarrollador())
            shell.content = ft.Column(
                spacing=16,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=all_controls,
            )
        else:
            page.controls.clear()
            page.add(*all_controls)
        page.update()

    def _get_service() -> GameService | None:
        existing = state_holder.get("service")
        if isinstance(existing, GameService):
            return existing
        settings = state_holder.get("settings")
        if not isinstance(settings, Settings):
            return None
        engine = create_engine_from_settings(settings)
        factory = create_session_factory(engine)
        service = GameService(factory)
        state_holder["service"] = service
        return service

    def show_home() -> None:
        global_error.value = ""
        active_games: list[SavedGameSummaryDTO] = []
        if state_holder.get("connection_ok"):
            service = _get_service()
            if service is not None:
                try:
                    active_games = service.list_active_games()
                except Exception:  # noqa: BLE001
                    active_games = []
        state_holder["active_games"] = active_games

        controls = build_home_controls(
            connection_ok=bool(state_holder.get("connection_ok")),
            status_text=status,
            on_recheck_connection=run_check,
            on_new_game=show_setup,
            active_games=active_games,
            on_resume_game=handle_resume_game,
        )
        _set_page_controls(controls)

    def show_setup() -> None:
        global_error.value = ""
        controller = SetupViewController(
            on_back=show_home,
            on_start_game=handle_start_game,
        )
        _set_page_controls([controller.build()])

    def show_game(service: GameService) -> None:
        categories = service.list_available_categories()
        controller = GameViewController(
            service=service,
            categories=categories,
            on_game_finished=show_results,
            on_exit_to_home=show_home,
        )
        _set_page_controls([controller.build()])

    def show_results(final_state: GameStateDTO) -> None:
        global_error.value = ""
        _set_page_controls(
            [
                build_results_view(
                    state=final_state,
                    on_back_home=show_home,
                )
            ]
        )

    def handle_start_game(
        players: list[PlayerSetupDTO],
        end_mode: GameEndMode,
        target: int | None,
    ) -> None:
        service = _get_service()
        if service is None:
            global_error.value = "No hay conexión activa con la base de datos."
            page.update()
            return
        try:
            global_error.value = ""
            service.start_game(
                players,
                mode="roulette",
                end_mode=end_mode,
                target=target,
            )
            show_game(service)
        except Exception as err:  # noqa: BLE001
            global_error.value = f"No se pudo iniciar la partida: {err}"
            page.update()

    def handle_resume_game(game_id: int) -> None:
        service = _get_service()
        if service is None:
            return
        try:
            global_error.value = ""
            service.resume_game(game_id)
            show_game(service)
        except Exception as err:  # noqa: BLE001
            global_error.value = f"No se pudo reanudar la partida: {err}"
            page.update()

    def run_check(_event=None) -> None:
        status.value = CHECKING_TEXT
        page.update()
        try:
            settings = load_settings()
        except SettingsError as error:
            status.value = str(error)
            state_holder["connection_ok"] = False
            state_holder["settings"] = None
            state_holder["service"] = None
        else:
            result = check_connection(settings)
            status.value = result.message
            state_holder["connection_ok"] = result.ok
            state_holder["settings"] = settings if result.ok else None
            if not result.ok:
                state_holder["service"] = None
        show_home()

    run_check()