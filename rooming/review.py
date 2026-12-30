from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from .assign import assign
from .score import Scores


@dataclass
class Decisions:
    locked: dict = field(default_factory=dict)
    rejected: set = field(default_factory=set)
    disposition: dict = field(default_factory=dict)
    deferred: set = field(default_factory=set)


class Review:
    def __init__(self, scores: Scores):
        self.scores = scores
        self.run_id = uuid4().hex
        self.state = Decisions()
        self.history = []
        self.audit = []
        self.pending = assign(scores, {}, set())

    def alternatives(self, aid):
        if aid not in self.scores.ai:
            return []
        i = self.scores.ai[aid]
        return sorted(
            (h for h, j in self.scores.hi.items() if not self.scores.foreign[i, j]),
            key=lambda h: (-self.scores.values[i, self.scores.hi[h]], h),
        )

    def strong_candidates(self) -> list[tuple[str, str]]:
        if not self.scores.batch:
            return []
        return sorted(
            (aid, hid)
            for aid, hid in self.pending.items()
            if aid not in self.state.locked
            and aid not in self.state.deferred
            and hid not in self.state.locked.values()
            and self.scores.evidence(aid, hid).strong
        )

    def rejected_for(self, aid: str) -> list[str]:
        return sorted(hid for a, hid in self.state.rejected if a == aid)

    def act(
        self,
        action: str,
        aid: str = "",
        hid: str = "",
        reason: str = "",
        reviewer: str = "Coordinator",
    ):
        pair = aid, hid
        reason = reason.strip()
        if not reviewer.strip():
            raise ValueError("Enter a reviewer label.")
        if len(reason) > 512 or len(reviewer) > 80:
            raise ValueError("Shorten the note or reviewer label.")
        override = action == "Confirm link" and self.pending.get(aid) != hid
        before = self.state
        d = deepcopy(before)
        batch_pairs = None
        if action == "Undo":
            if not self.history:
                raise ValueError("No action to undo.")
            d, aid, hid = self.history.pop()
        elif action == "Confirm strong":
            batch_pairs = self.strong_candidates()
            if not batch_pairs:
                raise ValueError("No unflagged strong suggestions left to confirm.")
            for a_id, h_id in batch_pairs:
                d.locked[a_id] = h_id
                d.deferred.discard(a_id)
            reason = reason or "Confirmed unflagged strong suggestions"
        elif action in ("Confirm link", "Reject"):
            if aid not in self.scores.ai or hid not in self.scores.hi:
                raise ValueError("Choose two valid rows.")
            if self.scores.foreign[self.scores.ai[aid], self.scores.hi[hid]]:
                raise ValueError("Verify property mapping before linking across hotels.")
            if aid in d.locked or hid in d.locked.values():
                raise ValueError("Undo the existing confirmation first.")
            if pair in d.rejected:
                raise ValueError("Undo the rejection first.")
            if action == "Confirm link":
                ev = self.scores.evidence(aid, hid)
                if (self.pending.get(aid) != hid or ev.flags) and not reason:
                    raise ValueError("Explain the manual choice or warning.")
                d.locked[aid] = hid
            else:
                d.rejected.add(pair)
            d.deferred.discard(aid)
        elif action == "Unlink":
            if aid not in d.locked:
                raise ValueError("This record is not confirmed.")
            if not reason:
                raise ValueError("Explain why this confirmation is being undone.")
            hid = d.locked.pop(aid)
            d.disposition.pop(aid, None)
        elif action == "Restore candidate":
            if pair not in d.rejected:
                raise ValueError("This candidate is not currently rejected.")
            if not reason:
                raise ValueError("Explain why this candidate is being restored.")
            d.rejected.discard(pair)
        elif action == "Leave unresolved":
            if aid not in self.scores.ai or aid in d.locked:
                raise ValueError("Select an unconfirmed agency row.")
            d.deferred.add(aid)
        elif action in ("Accepted difference", "Correction requested", "Resolved", "Open"):
            if not hid or d.locked.get(aid) != hid:
                raise ValueError("Confirm this link first.")
            if not reason:
                raise ValueError("Add a reason or evidence of the hotel response.")
            if (
                d.disposition.get(aid, ("",))[0] == "Correction requested"
                and action == "Accepted difference"
            ):
                raise ValueError("Resolve the outstanding request with evidence first.")
            d.disposition[aid] = (action, reason)
        else:
            raise ValueError("Unknown action.")
        if d == before:
            raise ValueError("Already recorded.")
        if action != "Undo":
            self.history.append((before, aid, hid))
        self.state = d
        self.pending = assign(self.scores, d.locked, d.rejected)

        def snapshot(data, a_key, h_key):
            return {
                "link": data.locked.get(a_key),
                "rejected": (a_key, h_key) in data.rejected,
                "deferred": a_key in data.deferred,
                "issue": data.disposition.get(a_key),
            }

        utc = datetime.now(UTC).isoformat()
        if batch_pairs is not None:
            batch_id = uuid4().hex[:12]
            for a_id, h_id in batch_pairs:
                self.audit.append(
                    dict(
                        utc=utc,
                        run=self.run_id,
                        agency=a_id,
                        hotel=h_id,
                        action="Confirm link",
                        before=snapshot(before, a_id, h_id),
                        after=snapshot(d, a_id, h_id),
                        reason=reason,
                        reviewer=reviewer,
                        batch=batch_id,
                    )
                )
        else:
            self.audit.append(
                dict(
                    utc=utc,
                    run=self.run_id,
                    agency=aid,
                    hotel=hid,
                    action=action,
                    override=override,
                    before=snapshot(before, aid, hid),
                    after=snapshot(d, aid, hid),
                    reason=reason,
                    reviewer=reviewer,
                )
            )
