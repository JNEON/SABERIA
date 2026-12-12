"""Componentes visuales reutilizables y responsivos para SABERIA."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from saberia.ui.theme import (
    BG_SURFACE,
    BORDER_LIGHT,
    BRAND_PRIMARY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    get_category_style,
)


def get_control_page(control: ft.Control) -> Any:
    """Devuelve la página del control o None si aún no está montado en Flet 1.1.2."""
    try:
        return control.page
    except RuntimeError:
        return None


def safe_update(control: ft.Control) -> None:
    """Actualiza el control solo si ya fue agregado a la página."""
    if get_control_page(control) is not None:
        control.update()


def make_border(width: float, color: str) -> Any:
    """Construye un borde compatible con Flet 1.1.2 (ft.Border.all) y versiones previas."""
    border_cls = getattr(ft, "Border", None)
    if border_cls is not None and hasattr(border_cls, "all"):
        return border_cls.all(width, color)
    legacy_border = getattr(ft, "border", None)
    if legacy_border is not None and hasattr(legacy_border, "all"):
        return legacy_border.all(width, color)
    return None


def make_padding(*, horizontal: float = 0, vertical: float = 0) -> Any:
    """Construye padding simétrico compatible con Flet 1.1.2 y versiones previas."""
    padding_cls = getattr(ft, "Padding", None)
    if padding_cls is not None and hasattr(padding_cls, "symmetric"):
        return padding_cls.symmetric(horizontal=horizontal, vertical=vertical)
    legacy_padding = getattr(ft, "padding", None)
    if legacy_padding is not None and hasattr(legacy_padding, "symmetric"):
        return legacy_padding.symmetric(horizontal=horizontal, vertical=vertical)
    return None


def make_button(
    label: str,
    on_click: Callable[[Any], None] | None,
    *,
    primary: bool = True,
    disabled: bool = False,
    bgcolor: str | None = None,
    color: str | None = None,
) -> ft.Control:
    """Construye un botón compatible con Flet 1.1.2 y stubs de pruebas."""
    button_cls = getattr(ft, "Button", None) or ft.ElevatedButton
    kwargs: dict[str, Any] = {"on_click": on_click, "disabled": disabled}
    if bgcolor is not None:
        kwargs["bgcolor"] = bgcolor
    elif primary:
        kwargs["bgcolor"] = BRAND_PRIMARY
    if color is not None:
        kwargs["color"] = color
    elif primary:
        kwargs["color"] = "#FFFFFF"

    try:
        return button_cls(label, **kwargs)
    except TypeError:
        return button_cls(label, on_click=on_click)


def build_card(content: ft.Control, *, padding: int = 20, bgcolor: str = BG_SURFACE) -> ft.Control:
    """Envuelve un bloque en una tarjeta limpia con borde suave."""
    container_cls = getattr(ft, "Container", None)
    if container_cls is None:
        return content
    return container_cls(
        content=content,
        bgcolor=bgcolor,
        padding=padding,
        border_radius=16,
        border=make_border(1, BORDER_LIGHT),
    )


def build_header(title: str, subtitle: str, *, trailing: ft.Control | None = None) -> ft.Control:
    """Encabezado superior adaptable sin conflictos de expansión en Flet 1.1.2."""
    title_col = ft.Column(
        controls=[
            ft.Text(title, size=28, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ft.Text(subtitle, size=14, color=TEXT_SECONDARY),
        ],
        spacing=2,
        tight=True,
    )
    if trailing is None or not hasattr(ft, "Row"):
        return title_col
    return ft.Row(
        controls=[title_col, trailing],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        wrap=True,
        spacing=12,
    )


def build_category_pill(code: str, name: str, index: int = 0) -> ft.Control:
    """Insignia cromática de categoría."""
    style = get_category_style(code, index)
    if not hasattr(ft, "Container") or not hasattr(ft, "Row"):
        return ft.Text(f"[{code}] {name}")
    return ft.Container(
        bgcolor=style.soft_bg,
        border_radius=20,
        padding=make_padding(horizontal=14, vertical=8),
        content=ft.Row(
            tight=True,
            spacing=8,
            controls=[
                ft.Container(
                    bgcolor=style.primary,
                    border_radius=12,
                    padding=make_padding(horizontal=8, vertical=2),
                    content=ft.Text(
                        style.badge,
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color="#FFFFFF",
                    ),
                ),
                ft.Text(
                    name,
                    size=14,
                    weight=ft.FontWeight.W_600,
                    color=style.primary,
                ),
            ],
        ),
    )