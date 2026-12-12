"""Componente visual de ruleta circular giratoria para SABERIA."""

from __future__ import annotations

import asyncio
import base64
import math
import random
from collections.abc import Callable, Sequence
from xml.sax.saxutils import escape

import flet as ft

from saberia.application.dto import CategoryDTO
from saberia.ui.components.widgets import safe_update
from saberia.ui.theme import BRAND_ACCENT, TEXT_PRIMARY, get_category_style

_DEFAULT_ICONS: dict[str, str] = {
    "SCI": "🔬",
    "CIENCIAS": "🔬",
    "HIS": "🏛️",
    "HISTORIA": "🏛️",
    "NAT": "🌿",
    "NATURALEZA": "🌿",
    "ART": "🎨",
    "ARTE": "🎨",
    "LEN": "📖",
    "LENGUAJE": "📖",
    "MAT": "📐",
    "MATEMATICAS": "📐",
    "GEO": "🌍",
    "GEOGRAFIA": "🌍",
    "CUL": "🎭",
    "CULTURA": "🎭",
}


def _category_icon(code: str) -> str:
    return _DEFAULT_ICONS.get(code.strip().upper(), "⭐")


def _build_wheel_svg(sectors: Sequence[CategoryDTO], size: int = 340) -> str:
    """Genera el SVG vectorial de la ruleta circular con sectores y etiquetas radiales."""
    cx = size / 2.0
    cy = size / 2.0
    outer_r = (size / 2.0) - 8.0
    inner_r = 44.0
    total = len(sectors)
    slice_deg = 360.0 / total

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}">',
        f'<circle cx="{cx}" cy="{cy}" r="{outer_r + 5}" fill="#1E242B" opacity="0.12"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{outer_r + 2}" fill="#FFFFFF" '
        'stroke="#E4DFD5" stroke-width="3"/>',
    ]

    for idx, cat in enumerate(sectors):
        style = get_category_style(cat.code, idx)
        start_deg = idx * slice_deg
        end_deg = start_deg + slice_deg
        mid_deg = start_deg + (slice_deg / 2.0)

        start_rad = math.radians(start_deg)
        end_rad = math.radians(end_deg)
        x1 = cx + outer_r * math.cos(start_rad)
        y1 = cy + outer_r * math.sin(start_rad)
        x2 = cx + outer_r * math.cos(end_rad)
        y2 = cy + outer_r * math.sin(end_rad)
        large_arc = 1 if slice_deg > 180 else 0

        path_d = (
            f"M {cx:.2f} {cy:.2f} "
            f"L {x1:.2f} {y1:.2f} "
            f"A {outer_r:.2f} {outer_r:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
        )
        parts.append(
            f'<path d="{path_d}" fill="{style.primary}" '
            'stroke="#FFFFFF" stroke-width="2.5"/>'
        )

        text_r = (outer_r + inner_r) * 0.56
        mid_rad = math.radians(mid_deg)
        tx = cx + text_r * math.cos(mid_rad)
        ty = cy + text_r * math.sin(mid_rad)

        norm_angle = mid_deg % 360.0
        rotate_deg = norm_angle + 180.0 if 90.0 < norm_angle < 270.0 else norm_angle

        icon = _category_icon(cat.code)
        short_name = cat.name if len(cat.name) <= 13 else f"{cat.name[:12]}…"
        label = escape(f"{icon} {short_name}")

        parts.append(
            f'<text x="{tx:.2f}" y="{ty:.2f}" fill="#FFFFFF" '
            'font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" '
            'text-anchor="middle" dominant-baseline="central" '
            f'transform="rotate({rotate_deg:.2f} {tx:.2f} {ty:.2f})">{label}</text>'
        )

    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{inner_r}" fill="#FFFFFF" '
        'stroke="#E4DFD5" stroke-width="3"/>'
    )
    parts.append("</svg>")
    raw = "".join(parts).encode("utf-8")
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _build_pointer_svg() -> str:
    """Construye el puntero triangular fijo situado a la izquierda de la ruleta."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="34" height="36" viewBox="0 0 34 36">'
        '<polygon points="2,4 32,18 2,32" fill="#F59E0B" stroke="#FFFFFF" stroke-width="2.5"/>'
        "</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


class SpinningRouletteWidget:
    """Ruleta circular interactiva con animación de desaceleración y selección exacta."""

    def __init__(
        self,
        categories: Sequence[CategoryDTO],
        *,
        on_spin_complete: Callable[[CategoryDTO], None],
        size: int = 330,
    ) -> None:
        if not categories:
            raise ValueError("La ruleta requiere al menos una categoría.")
        self._categories = list(categories)
        self._on_spin_complete = on_spin_complete
        self._size = size
        self._spinning = False
        self._current_deg = 0.0

        sectors: list[CategoryDTO] = []
        while len(sectors) < 8:
            sectors.extend(self._categories)
        self._sectors = sectors

        self._wheel_img = ft.Image(
            src=_build_wheel_svg(self._sectors, size=size),
            width=size,
            height=size,
        )
        self._wheel_rotor = ft.Container(
            width=size,
            height=size,
            rotate=0.0,
            content=self._wheel_img,
        )
        self._status_label = ft.Text(
            "Pulsa GIRAR en el centro de la ruleta",
            size=15,
            weight=ft.FontWeight.W_600,
            color=TEXT_PRIMARY,
        )

    def build(self) -> ft.Control:
        """Devuelve el componente visual completo de la ruleta con puntero y botón central."""
        hub_size = 82
        wheel_left = 18
        hub_offset = (self._size - hub_size) / 2.0
        pointer_top = (self._size - 36) / 2.0

        center_hub = ft.Container(
            left=wheel_left + hub_offset,
            top=hub_offset,
            width=hub_size,
            height=hub_size,
            border_radius=hub_size / 2.0,
            bgcolor="#FFFFFF",
            alignment=ft.Alignment.CENTER if hasattr(ft, "Alignment") else None,
            on_click=self._handle_spin_click,
            content=ft.Text(
                "GIRAR",
                size=15,
                weight=ft.FontWeight.BOLD,
                color=BRAND_ACCENT,
            ),
        )

        pointer = ft.Container(
            left=0,
            top=pointer_top,
            content=ft.Image(src=_build_pointer_svg(), width=34, height=36),
        )

        wheel_stage = ft.Stack(
            width=self._size + wheel_left,
            height=self._size,
            controls=[
                ft.Container(left=wheel_left, top=0, content=self._wheel_rotor),
                pointer,
                center_hub,
            ],
        )

        return ft.Column(
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[wheel_stage, self._status_label],
        )

    def trigger_spin(self, page: ft.Page | None) -> None:
        """Inicia el giro de la ruleta desde el botón principal o desde el centro."""
        if self._spinning:
            return
        target_sector = random.randrange(len(self._sectors))
        selected_category = self._sectors[target_sector]

        slice_deg = 360.0 / len(self._sectors)
        center_deg = (target_sector + 0.5) * slice_deg
        jitter = random.uniform(-slice_deg * 0.24, slice_deg * 0.24)
        target_offset = (180.0 - center_deg + jitter) % 360.0

        base_turns = 360.0 * random.randint(4, 6)
        current_mod = self._current_deg % 360.0
        delta = base_turns + ((target_offset - current_mod) % 360.0)
        end_deg = self._current_deg + delta

        if page is not None and hasattr(page, "run_task"):
            self._spinning = True
            page.run_task(self._animate_to, end_deg, selected_category)
        else:
            self._current_deg = end_deg
            self._wheel_rotor.rotate = math.radians(end_deg)
            self._status_label.value = f"Categoría seleccionada: {selected_category.name}"
            self._on_spin_complete(selected_category)

    def _handle_spin_click(self, _event) -> None:
        try:
            page = self._wheel_rotor.page
        except RuntimeError:
            page = None
        self.trigger_spin(page)

    async def _animate_to(self, end_deg: float, selected: CategoryDTO) -> None:
        start_deg = self._current_deg
        total_delta = end_deg - start_deg
        steps = 48
        self._status_label.value = "Girando ruleta..."
        self._status_label.color = BRAND_ACCENT
        safe_update(self._status_label)

        for step in range(1, steps + 1):
            t = step / steps
            eased = 1.0 - ((1.0 - t) ** 3)
            deg = start_deg + total_delta * eased
            self._wheel_rotor.rotate = math.radians(deg)
            safe_update(self._wheel_rotor)
            await asyncio.sleep(0.035)

        self._current_deg = end_deg
        self._status_label.value = f"¡Categoría: {selected.name}!"
        self._status_label.color = TEXT_PRIMARY
        safe_update(self._status_label)
        await asyncio.sleep(0.45)
        self._spinning = False
        self._on_spin_complete(selected)