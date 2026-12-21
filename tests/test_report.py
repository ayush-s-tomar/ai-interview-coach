from streamlit_app.report import (
    SKIPPED_ANSWER,
    escape_report_text,
    generate_report,
    score_bar,
    split_session_responses,
)


def score_data():
    return {
        "relevance": 8,
        "clarity": 7,
        "technical_accuracy": 9,
        "confidence": 8,
        "overall": 8,
        "feedback": "Good answer.",
        "improvement_tips": ["Add an example."],
    }


def test_report_escapes_text_and_handles_skipped_answers():
    scores = [score_data(), score_data()]
    session_data = {
        "role": "SDE",
        "candidate_name": "a < b",
        "questions": ["Explain this: a < b", "Skipped question"],
        "answers": ["a < b", SKIPPED_ANSWER],
        "scores": scores,
    }

    pdf = generate_report(session_data)
    answered, skipped_count = split_session_responses(
        session_data["questions"], session_data["answers"], scores
    )

    assert pdf.startswith(b"%PDF")
    assert len(answered) == 1
    assert skipped_count == 1


def test_report_generates_pdf_when_all_answers_are_skipped():
    session_data = {
        "questions": ["Question 1", "Question 2"],
        "answers": [SKIPPED_ANSWER, SKIPPED_ANSWER],
        "scores": [score_data(), score_data()],
    }

    pdf = generate_report(session_data)

    assert pdf.startswith(b"%PDF")
    assert split_session_responses(
        session_data["questions"], session_data["answers"], session_data["scores"]
    ) == ([], 2)


def test_score_bar_uses_ten_ascii_characters():
    assert score_bar(2.0) == "##--------"
    assert len(score_bar(2.0)) == 10


def test_report_hyphen_replacement():
    assert escape_report_text("up\u2011to\u2011date") == "up-to-date"
    assert escape_report_text("a\u2010b\u2011c\u2012d") == "a-b-c-d"
