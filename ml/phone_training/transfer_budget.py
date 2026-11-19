"""Persistent transfer accounting for one operator-owned acquisition process."""

import json
import os
from pathlib import Path
from threading import RLock
from uuid import uuid4


class TransferBudget:
    def __init__(self, path: Path, *, maximum_bytes: int, plan_sha256: str):
        if type(maximum_bytes) is not int or not 1 <= maximum_bytes <= 128 * 1024**2:
            raise ValueError("Expansion transfer cap must be at most 128 MiB")
        self.transfer_lock = RLock()
        self.path = path
        self.maximum = maximum_bytes
        self.binding = plan_sha256
        self.received = 0
        self.reservations = {}
        if path.exists():
            state = json.loads(path.read_text(encoding="utf-8"))
            if state["plan_sha256"] != plan_sha256 or state["maximum_bytes"] != maximum_bytes:
                raise ValueError("Transfer ledger belongs to another plan/budget")
            if (
                type(state["received_bytes"]) is not int
                or not 0 <= state["received_bytes"] <= maximum_bytes
            ):
                raise ValueError("Invalid transfer ledger")
            self.received = state["received_bytes"]
            reserved = state.get("reserved_bytes", 0)
            if type(reserved) is not int or not 0 <= reserved <= maximum_bytes - self.received:
                raise ValueError("Invalid in-flight transfer ledger")
            # After interruption, conservatively charge every outstanding reservation.
            self.received += reserved
        self._write()

    @property
    def remaining(self):
        with self.transfer_lock:
            return self.maximum - self.received - sum(self.reservations.values())

    def reserve(self, count):
        with self.transfer_lock:
            if type(count) is not int or not 0 <= count <= self.remaining:
                raise ValueError("Approved transfer budget exhausted")
            token = uuid4().hex
            self.reservations[token] = count
            self._write()
            return token

    def release(self, token):
        with self.transfer_lock:
            del self.reservations[token]
            self._write()

    def charge(self, count, *, reservation=None):
        with self.transfer_lock:
            available = (
                self.reservations[reservation] if reservation is not None else self.remaining
            )
            if type(count) is not int or not 0 <= count <= available:
                raise ValueError("Approved transfer budget exhausted")
            if reservation is not None:
                self.reservations[reservation] -= count
            self.received += count
            self._write()

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        pending = self.path.with_suffix(".pending.json")
        pending.write_text(
            json.dumps(
                {
                    "maximum_bytes": self.maximum,
                    "received_bytes": self.received,
                    "reserved_bytes": sum(self.reservations.values()),
                    "plan_sha256": self.binding,
                }
            ),
            encoding="utf-8",
        )
        os.replace(pending, self.path)
