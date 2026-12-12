"""Sistema de diseño, paleta por categoría y escalado por edad de SABERIA."""

from __future__ import annotations

from dataclasses import dataclass

from saberia.domain.enums import AgeGroup

# Paleta base cálida y de alto contraste
BG_CANVAS = "#FAF8F5"
BG_SURFACE = "#FFFFFF"
BG_SUBTLE = "#F2EFE9"
TEXT_PRIMARY = "#1E242B"
TEXT_SECONDARY = "#52606D"
BORDER_LIGHT = "#E4DFD5"

BRAND_PRIMARY = "#2B59C3"
BRAND_ACCENT = "#F59E0B"
SUCCESS_COLOR = "#15803D"
SUCCESS_BG = "#DCFCE7"
DANGER_COLOR = "#B91C1C"
DANGER_BG = "#FEE2E2"
WARNING_COLOR = "#B45309"
WARNING_BG = "#FEF3C7"


@dataclass(frozen=True)
class CategoryStyle:
    """Identidad visual (color, fondo suave e insignia) de una categoría."""

    primary: str
    soft_bg: str
    badge: str


_CATEGORY_PALETTE: tuple[CategoryStyle, ...] = (
    CategoryStyle(primary="#2563EB", soft_bg="#DBEAFE", badge="CI"),
    CategoryStyle(primary="#D97706", soft_bg="#FEF3C7", badge="HI"),
    CategoryStyle(primary="#059669", soft_bg="#D1FAE5", badge="NA"),
    CategoryStyle(primary="#7C3AED", soft_bg="#EDE9FE", badge="AR"),
    CategoryStyle(primary="#DB2777", soft_bg="#FCE7F3", badge="LE"),
    CategoryStyle(primary="#0891B2", soft_bg="#CFFAFE", badge="MA"),
    CategoryStyle(primary="#EA580C", soft_bg="#FFEDD5", badge="GE"),
    CategoryStyle(primary="#4F46E5", soft_bg="#E0E7FF", badge="CU"),
)

_KNOWN_CATEGORY_INDEX: dict[str, int] = {
    "SCI": 0,
    "CIENCIAS": 0,
    "HIS": 1,
    "HISTORIA": 1,
    "NAT": 2,
    "NATURALEZA": 2,
    "ART": 3,
    "ARTE": 3,
    "LEN": 4,
    "LENGUAJE": 4,
    "MAT": 5,
    "MATEMATICAS": 5,
    "GEO": 6,
    "GEOGRAFIA": 6,
}


def get_category_style(category_code: str, fallback_index: int = 0) -> CategoryStyle:
    """Devuelve un estilo consistente para cada código de categoría."""
    normalized = category_code.strip().upper()
    if normalized in _KNOWN_CATEGORY_INDEX:
        return _CATEGORY_PALETTE[_KNOWN_CATEGORY_INDEX[normalized]]
    idx = (sum(ord(ch) for ch in normalized) + fallback_index) % len(_CATEGORY_PALETTE)
    return _CATEGORY_PALETTE[idx]


@dataclass(frozen=True)
class AgeScale:
    """Escala tipográfica y táctil adaptada al rango de edad del jugador."""

    prompt_size: int
    option_size: int
    option_padding: int
    show_shape_markers: bool


def get_age_scale(age_group: AgeGroup) -> AgeScale:
    """Amplía tipografía y áreas táctiles para primeros lectores."""
    if age_group == AgeGroup.AGE_4_6:
        return AgeScale(
            prompt_size=26,
            option_size=20,
            option_padding=18,
            show_shape_markers=True,
        )
    if age_group == AgeGroup.AGE_7_9:
        return AgeScale(
            prompt_size=23,
            option_size=18,
            option_padding=16,
            show_shape_markers=True,
        )
    return AgeScale(
        prompt_size=20,
        option_size=16,
        option_padding=14,
        show_shape_markers=False,
    )