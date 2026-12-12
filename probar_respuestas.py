from saberia.domain.entities import Player
from saberia.domain.enums import AnswerStatus, Difficulty, QuestionType
from saberia.domain.entities import Question, QuestionOption
from saberia.engine.answer_processor import AnswerProcessor
from saberia.engine.score_manager import ScoreManager


def main():
    player1 = Player(
        player_id="JUGADOR-01",
        name="Ana",
        age=8,
    )

    player2 = Player(
        player_id="JUGADOR-02",
        name="Carlos",
        age=9,
    )

    question = Question(
        question_id="PREGUNTA-001",
        statement="¿Cuánto es 5 + 3?",
        competency_id="COMP-001",
        age_min=7,
        age_max=9,
        difficulty=Difficulty.VERY_BASIC,
        question_type=QuestionType.SINGLE_CHOICE,
        options=(
            QuestionOption("A", "6"),
            QuestionOption("B", "7"),
            QuestionOption("C", "8"),
            QuestionOption("D", "9"),
        ),
        correct_option_id="C",
        explanation="5 + 3 = 8.",
    )

    processor = AnswerProcessor()
    scores = ScoreManager()

    # Ana responde correctamente.
    answer1 = processor.process_selection(
        player1, question, "C", 5.2
    )
    print("Ana:", answer1.status.value)
    print("Puntos:", scores.register_answer(answer1))

    # Carlos responde incorrectamente.
    answer2 = processor.process_selection(
        player2, question, "A", 7.1
    )
    print("Carlos:", answer2.status.value)
    print("Puntos:", scores.register_answer(answer2))

    # Ana omite otra pregunta.
    skipped_question = Question(
        question_id="PREGUNTA-002",
        statement="¿Cuánto es 10 + 4?",
        competency_id="COMP-001",
        age_min=7,
        age_max=9,
        difficulty=Difficulty.VERY_BASIC,
        question_type=QuestionType.SINGLE_CHOICE,
        options=(
            QuestionOption("A", "12"),
            QuestionOption("B", "13"),
            QuestionOption("C", "14"),
            QuestionOption("D", "15"),
        ),
        correct_option_id="C",
    )

    answer3 = processor.process_skip(
        player1, skipped_question, 8.0
    )
    print("Ana:", answer3.status.value)
    print("Puntos:", scores.register_answer(answer3))

    # Carlos agota el tiempo en otra pregunta.
    timeout_question = Question(
        question_id="PREGUNTA-003",
        statement="¿Cuánto es 6 + 2?",
        competency_id="COMP-001",
        age_min=7,
        age_max=9,
        difficulty=Difficulty.VERY_BASIC,
        question_type=QuestionType.SINGLE_CHOICE,
        options=(
            QuestionOption("A", "6"),
            QuestionOption("B", "7"),
            QuestionOption("C", "8"),
            QuestionOption("D", "9"),
        ),
        correct_option_id="C",
    )

    answer4 = processor.process_timeout(
        player2, timeout_question, 15.0
    )
    print("Carlos:", answer4.status.value)
    print("Puntos:", scores.register_answer(answer4))

    print("\n--- RESULTADOS ---")

    for player_id, score in scores.get_all_scores().items():
        print(f"{player_id}: {score} puntos")

    print(f"Respuestas registradas: {len(scores.records)}")

    assert answer1.status == AnswerStatus.CORRECT
    assert answer2.status == AnswerStatus.INCORRECT
    assert answer3.status == AnswerStatus.SKIPPED
    assert answer4.status == AnswerStatus.TIMEOUT

    assert scores.get_score("JUGADOR-01") == 1
    assert scores.get_score("JUGADOR-02") == 0

    print("\nTodas las validaciones fueron exitosas.")


if __name__ == "__main__":
    main()