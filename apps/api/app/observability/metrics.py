"""Bounded in-process counters and timings for Atlas operations."""

import asyncio
import functools
import re
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Lock


@dataclass
class MetricStore:
    counters: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    timings: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def increment(self, name: str, value: int = 1) -> None:
        with self._lock:
            self.counters[name] += value

    def record_timing(self, name: str, duration_ms: float) -> None:
        with self._lock:
            self.timings[name].append(duration_ms)
            if len(self.timings[name]) > 1000:
                self.timings[name] = self.timings[name][-1000:]

    def avg_timing(self, name: str) -> float:
        with self._lock:
            values = self.timings.get(name, [])
            return sum(values) / len(values) if values else 0.0

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "counters": dict(self.counters),
                "avg_timings_ms": {
                    key: round(sum(values) / len(values), 2)
                    for key, values in self.timings.items()
                    if values
                },
            }

    def render_prometheus(self) -> str:
        with self._lock:
            counters = sorted(self.counters.items())
            timings = {
                name: sum(values) / len(values) for name, values in self.timings.items() if values
            }
        lines: list[str] = []
        for name, value in counters:
            metric = _prometheus_name(name)
            lines.extend([f"# TYPE atlas_{metric}_total counter", f"atlas_{metric}_total {value}"])
        for name, average in sorted(timings.items()):
            metric = _prometheus_name(name)
            lines.extend(
                [
                    f"# TYPE atlas_{metric}_avg_ms gauge",
                    f"atlas_{metric}_avg_ms {round(average, 2)}",
                ]
            )
        return "\n".join(lines) + "\n"


def _prometheus_name(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", name).strip("_").lower()


metrics = MetricStore()


def timed(metric_name: str) -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.monotonic()
            try:
                return await func(*args, **kwargs)
            finally:
                metrics.record_timing(metric_name, (time.monotonic() - start) * 1000)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start = time.monotonic()
            try:
                return func(*args, **kwargs)
            finally:
                metrics.record_timing(metric_name, (time.monotonic() - start) * 1000)

        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper

    return decorator
