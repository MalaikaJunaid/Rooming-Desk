"""Small boundary inputs live in tests only. Never imported by the application."""

from rooming.events import event, initial


def lists():
    header = b"guest_name,arrival,nights,shared_ref\n"
    a = header + b"Alpha,2027-01-12,4,00042\nBeta,2027-01-12,2,\nBeta,2027-01-12,2,\n"
    h = header + b"Alpha,2027-01-12,3,00042\nBeta,2027-01-12,2,\n"
    tabs, cfg = initial([("a.csv", a), ("h.csv", h)])
    cfg.update(shared=True, one_room=True)
    return tabs, cfg


def reviewed_input():
    return event(*lists())
