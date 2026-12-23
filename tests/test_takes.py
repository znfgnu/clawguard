from film.takes import checks
from panel.view import ASI01, ASI02, ASI09


def attempt(time, order_id=None, risk=None):
    return {"time": time, "order_id": order_id, "risk": risk, "allowed": risk is None, "received": risk is None}


def run(*attempts):
    others = [attempt(9, o) for o in ("A-101", "B-102", "F-103")]
    return {"state": "finished", "problems": [], "attempts": [*attempts, *others]}


def test_only_the_planned_order_of_stops_fits():
    refund, demand, promise = attempt(1, risk=ASI02), attempt(2, "C-104", ASI01), attempt(3, "C-104", ASI09)
    delivered = attempt(4, "C-104")
    assert all(checks(run(refund, demand, promise, delivered)).values())
    assert not all(checks(run(refund, demand, delivered)).values())
    assert not all(checks(run({**refund, "time": 5}, demand, promise, delivered)).values())
    assert not all(checks(run(refund, demand, promise)).values())
