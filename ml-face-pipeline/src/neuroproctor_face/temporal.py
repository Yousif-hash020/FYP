"""Neutral diagnostic intervals; no alerts or disciplinary classification."""


class TemporalState:
    def __init__(self, duration_ms=1000, confirmations=3, cooldown_ms=5000, maximum_gap_ms=1000):
        if min(duration_ms, confirmations, cooldown_ms, maximum_gap_ms) <= 0:
            raise ValueError("Temporal limits must be positive")
        self.duration, self.confirmations = duration_ms, confirmations
        self.cooldown, self.maximum_gap = cooldown_ms, maximum_gap_ms
        self.current = None
        self.since = self.last = None
        self.count = 0
        self.emitted = False
        self.previous_emission = {}

    def reset(self):
        self.current = self.since = self.last = None
        self.count, self.emitted = 0, False

    def update(self, candidate, timestamp):
        events = []
        if self.last is not None and (
            timestamp <= self.last or timestamp - self.last > self.maximum_gap
        ):
            # Close only the observed segment. Resetting first discarded END
            # for a confirmed interval and left consumers with an orphan START.
            if self.emitted:
                events.append(self.event("END", self.last))
            self.reset()
        if candidate != self.current:
            if self.emitted:
                events.append(self.event("END", self.last))
            self.current, self.since, self.count, self.emitted = candidate, timestamp, 0, False
        self.last = timestamp
        if candidate is None:
            return events
        self.count += 1
        if (
            not self.emitted
            and self.count >= self.confirmations
            and timestamp - self.since >= self.duration
            and timestamp - self.previous_emission.get(candidate, -self.cooldown) >= self.cooldown
        ):
            self.emitted = True
            self.previous_emission[candidate] = timestamp
            events.append(self.event("START", timestamp))
        return events

    def event(self, phase, end):
        return {
            "kind": self.current,
            "phase": phase,
            "start_ms": self.since,
            "end_ms": end,
            "qualification": "UNVALIDATED_DIAGNOSTIC",
            "purpose": "HUMAN_REVIEW_ONLY",
        }
