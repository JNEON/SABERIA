"""Punto de entrada principal de SABERIA."""

from __future__ import annotations

import os
import sys


def run() -> None:
    """Inicia la aplicación SABERIA en escritorio o en modo web."""
    try:
        import flet as ft
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "No se encontró la librería 'flet'. Instálala con: pip install flet"
        ) from exc

    from saberia.ui.app import main as app_main

    web_mode = "--web" in sys.argv or os.getenv("SABERIA_WEB") == "1"
    port = int(os.getenv("SABERIA_PORT", "8550"))

    if hasattr(ft, "run"):
        if web_mode:
            ft.run(app_main, view=ft.AppView.WEB_BROWSER, host="0.0.0.0", port=port)
        else:
            ft.run(app_main)
    else:
        if web_mode:
            ft.app(target=app_main, view=ft.AppView.WEB_BROWSER, host="0.0.0.0", port=port)
        else:
            ft.app(target=app_main)


if __name__ == "__main__":
    run()