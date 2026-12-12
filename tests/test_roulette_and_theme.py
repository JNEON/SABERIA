"""Pruebas unitarias para la ruleta MVP y la escala adaptativa por edad."""

import pytest

from saberia.application.dto import CategoryDTO
from saberia.domain.enums import AgeGroup
from saberia.engine.modes.roulette import RouletteWheel
from saberia.ui.theme import get_age_scale, get_category_style


def test_roulette_wheel_spins_and_lands_on_selected_category() -> None:
    categories = [
        CategoryDTO(code="SCI", name="Ciencias"),
        CategoryDTO(code="HIS", name="Historia"),
        CategoryDTO(code="NAT", name="Naturaleza"),
    ]
    wheel = RouletteWheel(categories, rng_seed=12)
    result = wheel.spin(full_turns=2)

    assert result.selected_category == categories[result.selected_index]
    assert result.sequence_indices[-1] == result.selected_index
    assert len(result.sequence_indices) >= len(categories) * 2


def test_roulette_requires_at_least_one_category() -> None:
    with pytest.raises(ValueError):
        RouletteWheel([])


def test_age_scale_enlarges_controls_for_younger_players() -> None:
    young = get_age_scale(AgeGroup.AGE_4_6)
    adult = get_age_scale(AgeGroup.AGE_18_PLUS)

    assert young.prompt_size > adult.prompt_size
    assert young.show_shape_markers is True
    assert adult.show_shape_markers is False
    assert get_category_style("SCI").primary != get_category_style("HIS").primary