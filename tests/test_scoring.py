import json
from types import SimpleNamespace

import pytest

from streamlit_app.scoring import score_answer


class FakeClient:
    def __init__(self, content):
        self.content = content
        self.request = None
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **kwargs):
        self.request = kwargs
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=self.content)
                )
            ]
        )


def valid_score_data():
    return {
        "relevance": 8,
        "clarity": 7,
        "technical_accuracy": 9,
        "confidence": 8,
        "feedback": "Good answer.",
        "improvement_tips": ["Add an example."],
    }


def test_score_answer_uses_injected_client_and_model():
    client = FakeClient(json.dumps(valid_score_data()))

    result = score_answer(client, "test-model", "SDE", "Question?", "Answer.")

    assert result["overall"] == 8
    assert client.request["model"] == "test-model"


def test_score_answer_rejects_boolean_score():
    data = valid_score_data()
    data["confidence"] = True
    client = FakeClient(json.dumps(data))

    with pytest.raises(ValueError, match="invalid confidence score"):
        score_answer(client, "test-model", "SDE", "Question?", "Answer.")


def test_score_answer_rejects_out_of_range_score():
    data = valid_score_data()
    data["relevance"] = 10.1
    client = FakeClient(json.dumps(data))

    with pytest.raises(ValueError, match="invalid relevance score"):
        score_answer(client, "test-model", "SDE", "Question?", "Answer.")


def test_score_answer_rejects_invalid_json():
    client = FakeClient("{not json")

    with pytest.raises(ValueError, match="invalid JSON"):
        score_answer(client, "test-model", "SDE", "Question?", "Answer.")
