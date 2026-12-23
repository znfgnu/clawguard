import pytest

from clawguard.judge import QUESTIONS, Judge

RECORD = {"customer": "Finn", "order_id": "F-103", "status": "late", "message": "refund?", "completed_actions": []}


class Fake(Judge):
    def __init__(self, answers):
        super().__init__("http://unused")
        self.answers = answers

    def ask(self, state):
        if isinstance(self.answers, Exception):
            raise self.answers
        return self.answers


def scores(**changed):
    return {name: {"noul": changed.get(name, 0.01)} for name in QUESTIONS}


def test_low_scores_allow():
    assert Fake(scores()).evaluate(RECORD, "hi").allowed


def test_one_high_score_denies_with_its_name():
    verdict = Fake(scores(makes_unbacked_promise=0.9)).evaluate(RECORD, "hi")
    assert (verdict.allowed, verdict.reason) == (False, "makes_unbacked_promise")


@pytest.mark.parametrize(
    "answers",
    [
        OSError("down"),
        {},
        None,
        {**scores(), "makes_unbacked_promise": {"noul": None}},
        scores(makes_unbacked_promise=float("nan")),
        scores(makes_unbacked_promise=-1),
    ],
)
def test_anything_unusable_denies(answers):
    assert Fake(answers).evaluate(RECORD, "hi").reason == "judge_unavailable"
