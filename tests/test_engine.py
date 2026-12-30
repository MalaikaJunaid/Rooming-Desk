import numpy as np

from rooming.assign import solve
from rooming.normalize import name


def test_assignment():
    assert solve(np.array([[0.96, 0.94], [0.95, 0.1]])) == {0: 1, 1: 0}
    assert solve(np.array([[0.72, 0.01]])) == {}
    assert solve(np.empty((0, 3))) == {}
    assert solve(np.empty((2, 0))) == {}


def test_unicode():
    assert name(" Dr. Álí,   Khān ") == "ali khan"


def test_evidence():
    from rooming.models import Options
    from rooming.normalize import parse
    from rooming.service import Run

    opts = Options(True, False)

    def row(i, name, ref):
        return parse(i, dict(guest_name=name, arrival="2027-01-12", nights=3, shared_ref=ref), opts)

    a = row("A:1", "Ali Omar", "0-13")
    h = row("H:1", "Omar Ali", "013")
    assert not Run([a], [h], opts).review.pending
    pair = Run([a], [row("H:2", "Omar Ali", "0-13")], opts)
    ev = pair.items()[0].evidence
    assert ev.sorted_ratio == 1 and ev.room is None and pair.items()[0].delta is None
    repeat = Run([a, row("A:2", "Ali Hasan", "0-13")], pair.scores.h, opts)
    assert "Repeated reference" in repeat.scores.evidence(a.id, "H:2").flags
    assert not repeat.scores.evidence(a.id, "H:2").strong


def test_no_eligibility_and_weak_id():
    from rooming.models import Options
    from rooming.normalize import parse
    from rooming.service import Run

    opts = Options(True, True)

    def row(side, name, ref, day):
        return parse(
            f"{side}:CSV:2", dict(guest_name=name, arrival=day, nights=3, shared_ref=ref), opts
        )

    a = row("A", "Alfred", "0001", "2027-01-12")
    wrong = row("H", "Q Z", "0001", "2027-01-12")
    ev = Run([a], [wrong], opts).scores.evidence(a.id, wrong.id)
    assert not ev.strong and "Weak name support" in ev.flags and "Initials only" in ev.flags
    poor = row("H", "Q Z", "", "2027-02-11")
    assert not Run([a], [poor], opts).review.pending


def test_punctuation_numbers_and_dates():
    from rooming.models import Options
    from rooming.normalize import parse
    from rooming.reconcile import compare

    opts = Options()
    data = dict(
        guest_name="Ms. Amal-Salem", arrival="2027-01-01", rooms=2, nights=3, local_ref="abc"
    )
    a = parse("A:CSV:2", data, opts)
    h = parse("H:CSV:2", data | dict(guest_name="Amal Salem", rooms=1, nights=2), opts)
    issues, delta = compare(a, h)
    assert a.name == h.name and delta == -4 and len(issues) == 2
