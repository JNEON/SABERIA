# SABERIA — Fase 1: turnos, rondas y estadísticas

## Archivos incluidos

Copiar el contenido de `src/saberia/` sobre la misma ruta del proyecto actual y agregar las pruebas de `tests/`.

- `domain/enums.py`: agrega `GameEndMode` y conserva las enumeraciones existentes.
- `domain/game_config.py`: configuración de cierre por rondas, preguntas por jugador o modalidad libre.
- `domain/entities.py`: amplía `GameSession` con el turno actual, ronda, participantes que completaron su turno y conteo de preguntas.
- `engine/turn_manager.py`: coordina turnos, guardado lógico de ronda y finalización manual.
- `engine/score_manager.py`: amplía el resumen por jugador con correctas, incorrectas, omitidas, tiempo agotado y ayudas.

## Comportamiento

1. Cada jugador responde una pregunta por ronda.
2. `complete_turn()` avanza al siguiente participante.
3. Cuando todos completan su turno, `save_round()` permite guardar la ronda.
4. El valor booleano que devuelve `save_round()` indica si se alcanzó el límite configurado. No finaliza automáticamente la partida; la interfaz puede mostrar la opción de finalizar o continuar.
5. `finish_game()` permite finalizar manualmente incluso con una ronda abierta.
6. `ScoreManager(player_ids)` incluye también jugadores que aún no han respondido en el resumen con valores cero.

## Importante: alcance de esta fase

`TurnManager.save_round()` actualiza el estado de dominio en memoria. Todavía no escribe la ronda en MariaDB. La siguiente fase implementará el repositorio de partidas y la persistencia de rondas/resultados usando los modelos existentes (`Game`, `GamePlayer`, `GameTurn`). No ejecutar migraciones con este paquete: no incluye cambios de esquema.

## Validación

Pruebas añadidas:
- `tests/test_turn_manager.py`
- `tests/test_score_manager.py`

Validación aislada ejecutada sobre los módulos incluidos: **9 pruebas aprobadas**. Ruff no está instalado en el entorno de generación, por lo que debe ejecutarse en el entorno local del proyecto.
