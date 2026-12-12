"""Vista de configuración de participantes y reglas de partida."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from saberia.application.dto import PlayerSetupDTO
from saberia.domain.enums import AgeGroup, Difficulty, GameEndMode
from saberia.ui.components.widgets import build_card, build_header, make_button, safe_update
from saberia.ui.theme import DANGER_COLOR, TEXT_PRIMARY, TEXT_SECONDARY


@dataclass
class _PlayerRowDraft:
    name: str
    age: str
    difficulty: str
    timer: str


class SetupViewController:
    """Gestiona el formulario dinámico de 2 a 8 jugadores."""

    def __init__(
        self,
        *,
        on_back: Callable[[], None],
        on_start_game: Callable[[list[PlayerSetupDTO], GameEndMode, int | None], None],
    ) -> None:
        self._on_back = on_back
        self._on_start_game = on_start_game
        self._drafts: list[_PlayerRowDraft] = [
            _PlayerRowDraft(name="Jugador 1", age="10", difficulty="2", timer="30"),
            _PlayerRowDraft(name="Jugador 2", age="32", difficulty="2", timer="30"),
        ]
        self._end_mode: str = GameEndMode.ROUNDS.value
        self._target: str = "3"
        self._error_text = ft.Text("", color=DANGER_COLOR, size=14)
        self._container = ft.Column(spacing=14)

    def build(self) -> ft.Control:
        self._rebuild()
        return self._container

    def _sync_from_controls(
        self,
        row_controls: list[tuple[ft.TextField, ft.TextField, ft.Dropdown, ft.Dropdown]],
        end_mode_dd: ft.Dropdown,
        target_tf: ft.TextField,
    ) -> None:
        for idx, (name_tf, age_tf, diff_dd, timer_dd) in enumerate(row_controls):
            self._drafts[idx] = _PlayerRowDraft(
                name=name_tf.value or "",
                age=age_tf.value or "",
                difficulty=diff_dd.value or "2",
                timer=timer_dd.value or "30",
            )
        self._end_mode = end_mode_dd.value or GameEndMode.FREE.value
        self._target = target_tf.value or "3"

    def _rebuild(self) -> None:
        row_controls: list[tuple[ft.TextField, ft.TextField, ft.Dropdown, ft.Dropdown]] = []
        player_cards: list[ft.Control] = []

        end_mode_dd = ft.Dropdown(
            label="Duración de partida",
            value=self._end_mode,
            width=240,
            options=[
                ft.dropdown.Option(GameEndMode.ROUNDS.value, "Por número de rondas"),
                ft.dropdown.Option(
                    GameEndMode.QUESTIONS_PER_PLAYER.value,
                    "Preguntas por jugador",
                ),
                ft.dropdown.Option(GameEndMode.FREE.value, "Libre (cierre manual)"),
            ],
        )
        target_tf = ft.TextField(
            label="Cantidad (si aplica)",
            value=self._target,
            width=170,
        )

        for idx, draft in enumerate(self._drafts):
            age_badge = self._age_label(draft.age)
            name_tf = ft.TextField(
                label="Nombre",
                value=draft.name,
                width=240,
            )
            age_tf = ft.TextField(
                label=f"Edad ({age_badge})",
                value=draft.age,
                width=140,
            )
            diff_dd = ft.Dropdown(
                label="Dificultad",
                value=draft.difficulty,
                width=170,
                options=[
                    ft.dropdown.Option(str(d.value), f"{d.value} · {d.label}")
                    for d in Difficulty
                ],
            )
            timer_dd = ft.Dropdown(
                label="Tiempo",
                value=draft.timer,
                width=130,
                options=[
                    ft.dropdown.Option(str(sec), f"{sec} seg")
                    for sec in (10, 15, 20, 30, 45)
                ],
            )
            row_controls.append((name_tf, age_tf, diff_dd, timer_dd))

            card_header_items: list[ft.Control] = [
                ft.Text(
                    f"Jugador {idx + 1}",
                    size=15,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                ),
            ]
            if len(self._drafts) > 2:
                card_header_items.append(
                    make_button(
                        "Quitar",
                        lambda _e, remove_idx=idx: self._remove_player(
                            remove_idx, row_controls, end_mode_dd, target_tf
                        ),
                        primary=False,
                    )
                )

            player_cards.append(
                build_card(
                    ft.Column(
                        spacing=10,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=card_header_items,
                            ),
                            ft.Row(
                                wrap=True,
                                spacing=10,
                                controls=[name_tf, age_tf, diff_dd, timer_dd],
                            ),
                        ],
                    ),
                    padding=14,
                )
            )

        actions = ft.Row(
            wrap=True,
            spacing=12,
            controls=[
                make_button(
                    "+ Agregar jugador",
                    lambda _e: self._add_player(row_controls, end_mode_dd, target_tf),
                    primary=False,
                    disabled=len(self._drafts) >= 8,
                ),
                make_button(
                    "Iniciar partida",
                    lambda _e: self._submit(row_controls, end_mode_dd, target_tf),
                    primary=True,
                ),
            ],
        )

        self._container.controls = [
            build_header(
                "Configurar partida",
                "Registra entre 2 y 8 jugadores; cada uno juega según su edad.",
                trailing=make_button("Volver al inicio", lambda _e: self._on_back(), primary=False),
            ),
            build_card(
                ft.Column(
                    spacing=10,
                    controls=[
                        ft.Text(
                            "Reglas de duración",
                            size=16,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Row(wrap=True, spacing=12, controls=[end_mode_dd, target_tf]),
                    ],
                ),
                padding=14,
            ),
            ft.Text(
                f"Participantes ({len(self._drafts)}/8)",
                size=16,
                weight=ft.FontWeight.BOLD,
                color=TEXT_SECONDARY,
            ),
            *player_cards,
            self._error_text,
            actions,
        ]
        safe_update(self._container)

    def _add_player(self, row_controls, end_mode_dd, target_tf) -> None:
        self._sync_from_controls(row_controls, end_mode_dd, target_tf)
        if len(self._drafts) < 8:
            next_num = len(self._drafts) + 1
            self._drafts.append(
                _PlayerRowDraft(
                    name=f"Jugador {next_num}",
                    age="12",
                    difficulty="2",
                    timer="30",
                )
            )
            self._error_text.value = ""
            self._rebuild()

    def _remove_player(self, index: int, row_controls, end_mode_dd, target_tf) -> None:
        self._sync_from_controls(row_controls, end_mode_dd, target_tf)
        if len(self._drafts) > 2:
            self._drafts.pop(index)
            self._error_text.value = ""
            self._rebuild()

    def _submit(self, row_controls, end_mode_dd, target_tf) -> None:
        self._sync_from_controls(row_controls, end_mode_dd, target_tf)
        try:
            players: list[PlayerSetupDTO] = []
            for idx, draft in enumerate(self._drafts, start=1):
                name = draft.name.strip()
                if not name:
                    raise ValueError(f"El nombre del jugador #{idx} es obligatorio.")
                try:
                    age = int(draft.age.strip())
                except ValueError as exc:
                    raise ValueError(f"La edad de '{name}' debe ser un número entero.") from exc
                AgeGroup.from_age(age)
                players.append(
                    PlayerSetupDTO(
                        name=name,
                        age=age,
                        difficulty=Difficulty(int(draft.difficulty)),
                        timer_seconds=int(draft.timer),
                    )
                )

            end_mode = GameEndMode(self._end_mode)
            target: int | None = None
            if end_mode != GameEndMode.FREE:
                try:
                    target = int(self._target.strip())
                except ValueError as exc:
                    raise ValueError(
                        "La cantidad de rondas o preguntas debe ser un entero."
                    ) from exc
                if target < 1:
                    raise ValueError("La cantidad debe ser mayor que cero.")

            self._error_text.value = ""
            self._on_start_game(players, end_mode, target)
        except ValueError as err:
            self._error_text.value = str(err)
            safe_update(self._error_text)

    @staticmethod
    def _age_label(raw_age: str) -> str:
        try:
            return AgeGroup.from_age(int(raw_age.strip())).label
        except ValueError:
            return "4+"