"""Vista principal de partida: Pass & Play, Ruleta circular, Pregunta y Feedback."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

import flet as ft

from saberia.application.dto import (
    CategoryDTO,
    GameStateDTO,
    TurnOutcomeDTO,
    TurnQuestionDTO,
)
from saberia.application.game_service import GameService
from saberia.domain.enums import AnswerStatus
from saberia.ui.components.roulette_wheel import SpinningRouletteWidget
from saberia.ui.components.widgets import (
    build_card,
    build_category_pill,
    build_header,
    get_control_page,
    make_border,
    make_button,
    make_padding,
    safe_update,
)
from saberia.ui.theme import (
    BG_SUBTLE,
    BG_SURFACE,
    BORDER_LIGHT,
    BRAND_PRIMARY,
    DANGER_BG,
    DANGER_COLOR,
    SUCCESS_BG,
    SUCCESS_COLOR,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING_BG,
    WARNING_COLOR,
    get_age_scale,
    get_category_style,
)

_SHAPE_MARKERS = ("●", "▲", "■", "◆", "★", "✚")


class GameViewController:
    """Controla la interacción del turno, ruleta circular, temporizador y feedback."""

    def __init__(
        self,
        *,
        service: GameService,
        categories: list[CategoryDTO],
        on_game_finished: Callable[[GameStateDTO], None],
        on_exit_to_home: Callable[[], None],
    ) -> None:
        self._service = service
        self._categories = categories
        self._category_map = {c.code: c.name for c in categories}
        self._on_game_finished = on_game_finished
        self._on_exit_to_home = on_exit_to_home

        self._selected_category: CategoryDTO | None = None
        self._last_outcome: TurnOutcomeDTO | None = None
        self._question_started_at: float | None = None
        self._timer_generation = 0
        self._timer_active = False
        self._banner_message = ""
        self._banner_is_error = False
        self._pending_timer: tuple[TurnQuestionDTO, ft.Text] | None = None

        self._wheel_widget = (
            SpinningRouletteWidget(
                categories,
                on_spin_complete=self._on_wheel_category_selected,
            )
            if categories
            else None
        )

        self._root = ft.Column(
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        if hasattr(self._root, "did_mount"):
            self._root.did_mount = self._on_root_mounted

    def build(self) -> ft.Control:
        self._render()
        return self._root

    def _on_root_mounted(self) -> None:
        if self._pending_timer is not None:
            question, timer_label = self._pending_timer
            self._pending_timer = None
            self._start_timer(question, timer_label)

    def _elapsed_seconds(self) -> float:
        if self._question_started_at is None:
            return 0.0
        return max(0.0, time.monotonic() - self._question_started_at)

    def _stop_timer(self) -> None:
        self._timer_active = False
        self._timer_generation += 1

    def _start_timer(self, question: TurnQuestionDTO, timer_label: ft.Text) -> None:
        self._stop_timer()
        page = get_control_page(self._root)
        if page is None:
            self._pending_timer = (question, timer_label)
            return

        self._pending_timer = None
        self._question_started_at = time.monotonic()
        self._timer_active = True
        generation = self._timer_generation
        limit = question.timer_seconds

        async def _tick() -> None:
            while self._timer_active and generation == self._timer_generation:
                elapsed = self._elapsed_seconds()
                remaining = max(0, int(round(limit - elapsed)))
                timer_label.value = f"Tiempo: {remaining}s"
                if remaining <= 5:
                    timer_label.color = DANGER_COLOR
                safe_update(timer_label)
                if elapsed >= limit:
                    self._timer_active = False
                    self._handle_timeout()
                    return
                await asyncio.sleep(0.25)

        if hasattr(page, "run_task"):
            page.run_task(_tick)

    def _render(self) -> None:
        state = self._service.get_state()
        if state.phase == "finished":
            self._stop_timer()
            self._on_game_finished(state)
            return

        controls: list[ft.Control] = [
            self._build_top_bar(state),
            self._build_scoreboard(state),
        ]
        if self._banner_message:
            controls.append(
                build_card(
                    ft.Text(
                        self._banner_message,
                        color=DANGER_COLOR if self._banner_is_error else SUCCESS_COLOR,
                        weight=ft.FontWeight.W_600,
                    ),
                    bgcolor=DANGER_BG if self._banner_is_error else SUCCESS_BG,
                    padding=12,
                )
            )

        if self._last_outcome is not None:
            controls.append(self._build_outcome_card(self._last_outcome))
        elif state.active_question is not None:
            controls.append(self._build_question_card(state.active_question))
        elif state.phase == "round_complete":
            controls.append(self._build_round_complete_card(state))
        else:
            controls.append(self._build_turn_ready_card(state))

        self._root.controls = controls
        safe_update(self._root)

    def _build_top_bar(self, state: GameStateDTO) -> ft.Control:
        if state.phase == "tie_breaker":
            subtitle = f"Muerte súbita · Ronda {state.tie_round_no} · Sin pistas ni puntos"
        else:
            subtitle = f"Partida #{state.game_id} · Ronda {state.current_round}"

        actions = ft.Row(
            wrap=True,
            spacing=8,
            controls=[
                make_button(
                    "Finalizar partida",
                    lambda _e: self._handle_finish_game(),
                    primary=False,
                ),
                make_button("Salir", lambda _e: self._handle_exit(), primary=False),
            ],
        )
        return build_header("SABERIA", subtitle, trailing=actions)

    def _build_scoreboard(self, state: GameStateDTO) -> ft.Control:
        active_id = state.current_player.game_player_id if state.current_player else None
        chips: list[ft.Control] = []
        for p in state.participants:
            is_active = p.game_player_id == active_id
            mark = " · Jugando" if is_active else (" · Listo" if p.completed_current_round else "")
            chips.append(
                ft.Container(
                    bgcolor="#EFF6FF" if is_active else BG_SUBTLE,
                    border_radius=12,
                    padding=make_padding(horizontal=12, vertical=8),
                    border=make_border(
                        2 if is_active else 1,
                        BRAND_PRIMARY if is_active else BORDER_LIGHT,
                    ),
                    content=ft.Column(
                        spacing=2,
                        tight=True,
                        controls=[
                            ft.Text(
                                f"{p.name} ({p.age_group.label}){mark}",
                                size=13,
                                weight=ft.FontWeight.BOLD if is_active else ft.FontWeight.W_600,
                                color=TEXT_PRIMARY,
                            ),
                            ft.Text(
                                f"{p.score} pts · Pistas: {p.hints_used}",
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                        ],
                    ),
                )
            )
        return build_card(ft.Row(wrap=True, spacing=10, controls=chips), padding=12)

    def _build_turn_ready_card(self, state: GameStateDTO) -> ft.Control:
        player = state.current_player
        if player is None:
            return build_card(ft.Text("Preparando siguiente turno..."))

        is_tb = state.phase == "tie_breaker"
        title = f"Desempate · Turno de {player.name}" if is_tb else f"Turno de {player.name}"
        if is_tb:
            cat_name = self._category_label(state.tie_category_code)
            diff_name = state.tie_difficulty.label if state.tie_difficulty else ""
            detail = f"Categoría: {cat_name} · Dificultad: {diff_name}"
        else:
            detail = f"Ronda {state.current_round} · {player.age} años · {player.timer_seconds}s"

        center_stage: list[ft.Control] = []
        if not is_tb:
            if self._wheel_widget is not None:
                center_stage.append(self._wheel_widget.build())
            else:
                center_stage.append(
                    ft.Container(
                        bgcolor=WARNING_BG,
                        border_radius=12,
                        padding=12,
                        content=ft.Text(
                            "Aviso: no hay categorías con preguntas 'published' en MariaDB.",
                            size=13,
                            color=WARNING_COLOR,
                        ),
                    )
                )

        btn_text = (
            "¡Estoy listo! Ver pregunta"
            if (is_tb or self._wheel_widget is None)
            else "¡Estoy listo! Girar ruleta"
        )
        return build_card(
            ft.Column(
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        bgcolor=WARNING_BG if is_tb else "#EFF6FF",
                        border_radius=12,
                        padding=14,
                        content=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Text(
                                    "Pasa el dispositivo al jugador en turno",
                                    size=13,
                                    weight=ft.FontWeight.W_600,
                                    color=WARNING_COLOR if is_tb else BRAND_PRIMARY,
                                ),
                                ft.Text(
                                    title,
                                    size=24,
                                    weight=ft.FontWeight.BOLD,
                                    color=TEXT_PRIMARY,
                                ),
                                ft.Text(detail, size=14, color=TEXT_SECONDARY),
                            ],
                        ),
                    ),
                    *center_stage,
                    make_button(
                        btn_text,
                        lambda _e: self._handle_ready_for_turn(is_tb),
                        primary=True,
                    ),
                ],
            )
        )

    def _build_question_card(self, question: TurnQuestionDTO) -> ft.Control:
        scale = get_age_scale(question.age_group)
        cat_code = question.tie_category_code or (
            self._selected_category.code if self._selected_category else "GENERAL"
        )
        cat_style = get_category_style(cat_code)
        timer_label = ft.Text(
            f"Tiempo: {question.timer_seconds}s",
            size=15,
            weight=ft.FontWeight.BOLD,
            color=BRAND_PRIMARY,
        )

        options: list[ft.Control] = []
        for idx, opt in enumerate(question.options):
            prefix = (
                f"{_SHAPE_MARKERS[idx % len(_SHAPE_MARKERS)]} "
                if scale.show_shape_markers
                else f"{chr(65 + idx)}. "
            )
            removed = opt.removed_by_hint
            oid = opt.option_id
            options.append(
                ft.Container(
                    opacity=0.38 if removed else 1.0,
                    bgcolor=BG_SUBTLE if removed else BG_SURFACE,
                    border_radius=14,
                    padding=scale.option_padding,
                    border=make_border(2, BORDER_LIGHT if removed else cat_style.primary),
                    on_click=(
                        None
                        if removed
                        else (lambda _e, target=oid: self._handle_answer(target))
                    ),
                    content=ft.Text(
                        f"{prefix}{opt.text}",
                        size=scale.option_size,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_SECONDARY if removed else TEXT_PRIMARY,
                    ),
                )
            )

        hint_text = "Usar pista (50/50)" if not question.hint_used else "Pista aplicada"
        card = build_card(
            ft.Column(
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Row(
                        wrap=True,
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            build_category_pill(cat_code, self._category_label(cat_code)),
                            ft.Row(
                                spacing=12,
                                controls=[
                                    ft.Text(
                                        f"{question.player_name} · {question.difficulty.label}",
                                        size=14,
                                        color=TEXT_SECONDARY,
                                    ),
                                    timer_label,
                                ],
                            ),
                        ],
                    ),
                    ft.Text(
                        question.statement,
                        size=scale.prompt_size,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Column(
                        spacing=10,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=options,
                    ),
                    ft.Row(
                        wrap=True,
                        spacing=12,
                        controls=[
                            make_button(
                                hint_text,
                                lambda _e: self._handle_hint(),
                                primary=False,
                                disabled=not question.hint_available,
                            ),
                            make_button(
                                "Omitir pregunta",
                                lambda _e: self._handle_skip(),
                                primary=False,
                            ),
                        ],
                    ),
                ],
            )
        )
        self._start_timer(question, timer_label)
        return card

    def _build_outcome_card(self, outcome: TurnOutcomeDTO) -> ft.Control:
        styles = {
            AnswerStatus.CORRECT: ("¡Respuesta correcta!", SUCCESS_BG, SUCCESS_COLOR),
            AnswerStatus.INCORRECT: ("Respuesta incorrecta", DANGER_BG, DANGER_COLOR),
            AnswerStatus.TIMEOUT: ("Se agotó el tiempo", WARNING_BG, WARNING_COLOR),
        }
        title, bg, fg = styles.get(
            outcome.status,
            ("Pregunta omitida", BG_SUBTLE, TEXT_SECONDARY),
        )
        note = (
            "Turno de desempate"
            if outcome.is_tie_breaker
            else f"+{outcome.points_awarded} punto · Total: {outcome.total_score} pts"
        )
        extra: list[ft.Control] = []
        if outcome.explanation:
            extra.append(
                ft.Container(
                    bgcolor=BG_SURFACE,
                    border_radius=12,
                    padding=14,
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(
                                "Para saber más",
                                size=13,
                                weight=ft.FontWeight.BOLD,
                                color=BRAND_PRIMARY,
                            ),
                            ft.Text(outcome.explanation, size=15, color=TEXT_PRIMARY),
                        ],
                    ),
                )
            )

        next_text = (
            "Ver podio final"
            if outcome.tie_breaker_resolved
            else ("Continuar" if outcome.round_ready_to_save else "Siguiente turno")
        )
        return build_card(
            ft.Column(
                spacing=14,
                controls=[
                    ft.Text(title, size=24, weight=ft.FontWeight.BOLD, color=fg),
                    ft.Text(f"{outcome.player_name} · {note}", size=15, color=TEXT_PRIMARY),
                    *extra,
                    make_button(next_text, lambda _e: self._handle_continue(outcome), primary=True),
                ],
            ),
            bgcolor=bg,
        )

    def _build_round_complete_card(self, state: GameStateDTO) -> ft.Control:
        notice = (
            "Se alcanzó el límite de la partida. Puedes finalizar o guardar y seguir."
            if state.limit_reached
            else "Todos los jugadores completaron su turno en esta ronda."
        )
        return build_card(
            ft.Column(
                spacing=14,
                controls=[
                    ft.Text(
                        f"Ronda {state.current_round} completada",
                        size=22,
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(notice, size=14, color=TEXT_SECONDARY),
                    ft.Row(
                        wrap=True,
                        spacing=12,
                        controls=[
                            make_button(
                                "Guardar ronda y continuar",
                                lambda _e: self._handle_save_round(),
                                primary=not state.limit_reached,
                            ),
                            make_button(
                                "Finalizar partida y ver resultados",
                                lambda _e: self._handle_finish_game(),
                                primary=state.limit_reached,
                            ),
                        ],
                    ),
                ],
            )
        )

    def _handle_ready_for_turn(self, is_tie_breaker: bool) -> None:
        self._banner_message = ""
        if is_tie_breaker or self._wheel_widget is None:
            self._selected_category = None
            try:
                self._service.draw_question_for_current_turn()
                self._render()
            except ValueError as err:
                self._show_error(str(err))
            return

        self._wheel_widget.trigger_spin(get_control_page(self._root))

    def _on_wheel_category_selected(self, selected: CategoryDTO) -> None:
        self._selected_category = selected
        try:
            self._service.draw_question_for_current_turn(category_code=selected.code)
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_hint(self) -> None:
        try:
            self._service.request_hint()
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_answer(self, option_id: str) -> None:
        elapsed = self._elapsed_seconds()
        self._stop_timer()
        try:
            self._last_outcome = self._service.submit_answer(option_id, elapsed_seconds=elapsed)
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_skip(self) -> None:
        elapsed = self._elapsed_seconds()
        self._stop_timer()
        try:
            self._last_outcome = self._service.skip_turn(elapsed_seconds=elapsed)
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_timeout(self) -> None:
        elapsed = self._elapsed_seconds()
        try:
            self._last_outcome = self._service.timeout_turn(elapsed_seconds=elapsed)
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_continue(self, outcome: TurnOutcomeDTO) -> None:
        self._last_outcome = None
        if outcome.tie_breaker_resolved:
            self._handle_finish_game()
            return
        self._render()

    def _handle_save_round(self) -> None:
        try:
            updated = self._service.save_round()
            self._banner_message = f"Ronda {updated.saved_rounds} guardada correctamente."
            self._banner_is_error = False
            self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_finish_game(self) -> None:
        self._stop_timer()
        try:
            state = self._service.finish_game()
            if state.phase == "finished":
                self._on_game_finished(state)
            else:
                self._banner_message = (
                    "¡Empate en primer lugar! Comienza la ronda de muerte súbita."
                )
                self._banner_is_error = False
                self._render()
        except ValueError as err:
            self._show_error(str(err))

    def _handle_exit(self) -> None:
        self._stop_timer()
        self._on_exit_to_home()

    def _show_error(self, message: str) -> None:
        self._banner_message = message
        self._banner_is_error = True
        self._render()

    def _category_label(self, code: str | None) -> str:
        if not code:
            return "General"
        return self._category_map.get(code, code)
        