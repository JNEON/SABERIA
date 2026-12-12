"""Pruebas de control de turnos y rondas."""

import pytest

from saberia.domain.entities import GameSession
from saberia.domain.enums import GameEndMode
from saberia.domain.game_config import GameConfig
from saberia.engine.turn_manager import TurnManager


def make_game(mode=GameEndMode.FREE, target=None):
    return GameSession(
        session_id="G-001",
        player_ids=("P-001", "P-002", "P-003"),
        config=GameConfig(end_mode=mode, target=target),
    )


def test_turn_order_advances_and_round_can_be_saved():
    game = make_game()
    manager = TurnManager()

    assert manager.get_current_player_id(game) == "P-001"
    assert manager.complete_turn(game, "P-001") is False
    assert manager.get_current_player_id(game) == "P-002"
    assert manager.complete_turn(game, "P-002") is False
    assert manager.get_current_player_id(game) == "P-003"
    assert manager.complete_turn(game, "P-003") is True

    assert game.is_round_ready_to_save
    assert manager.save_round(game) is False
    assert game.current_round == 2
    assert game.saved_rounds == 1
    assert manager.get_current_player_id(game) == "P-001"


def test_round_cannot_be_saved_before_all_players_finish():
    game = make_game()
    manager = TurnManager()
    manager.complete_turn(game, "P-001")

    with pytest.raises(ValueError, match="Todos los participantes"):
        manager.save_round(game)


def test_turn_cannot_be_completed_out_of_order():
    game = make_game()
    manager = TurnManager()

    with pytest.raises(ValueError, match="No corresponde el turno"):
        manager.complete_turn(game, "P-002")


def test_round_limit_is_reported_after_saving_configured_rounds():
    game = make_game(GameEndMode.ROUNDS, 2)
    manager = TurnManager()

    for _ in range(2):
        for player_id in game.player_ids:
            manager.complete_turn(game, player_id)
        reached = manager.save_round(game)

    assert reached is True
    assert game.is_finished is False


def test_questions_per_player_limit_is_reported_after_round():
    game = make_game(GameEndMode.QUESTIONS_PER_PLAYER, 1)
    manager = TurnManager()

    for player_id in game.player_ids:
        manager.complete_turn(game, player_id)

    assert manager.save_round(game) is True


def test_manual_finish_can_happen_during_open_round():
    game = make_game()
    manager = TurnManager()
    manager.complete_turn(game, "P-001")
    manager.finish_game(game)

    assert game.is_finished is True
    with pytest.raises(ValueError, match="ya finalizó"):
        manager.get_current_player_id(game)


def test_free_mode_has_no_automatic_limit():
    game = make_game()
    manager = TurnManager()

    for player_id in game.player_ids:
        manager.complete_turn(game, player_id)

    assert manager.save_round(game) is False
    assert game.limit_reached is False
