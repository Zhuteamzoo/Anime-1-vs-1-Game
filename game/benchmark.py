"""Record how long each frame's work takes and write a report."""

import json
from pathlib import Path

import numpy as np

LIMIT_MS = 12.0
WARMUP_SECONDS = 2.0


def summarize(ms: np.ndarray) -> dict[str, float]:
    return {
        "average": round(float(ms.mean()), 3),
        "p99": round(float(np.percentile(ms, 99)), 3),
        "worst": round(float(ms.max()), 3),
    }


class Benchmark:
    """Work = input events + logic + draw calls + graphics card. Refresh wait is excluded."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.rows: list[tuple[int, ...]] = []
        self.warmup: list[tuple[int, ...]] = []
        self.elapsed = -WARMUP_SECONDS
        self.ticks = 0
        self.focus_changes = 0  # someone switched apps, so the run was disturbed
        self.mouse_moves = 0

    def note_focus_change(self) -> None:
        if self.elapsed >= 0:
            self.focus_changes += 1

    def note_mouse_move(self) -> None:
        if self.elapsed >= 0:
            self.mouse_moves += 1

    def add(self, frame_ns: int, parts: tuple[int, int, int, int], ticks: int) -> bool:
        """Store one frame. Returns True once the run is complete."""
        if self.elapsed < 0:
            self.warmup.append(parts)
        else:
            self.rows.append(parts)
            self.ticks += ticks
        self.elapsed += frame_ns / 1e9
        return self.elapsed >= self.seconds

    def report(self, **details) -> dict:
        rows = np.array(self.rows, dtype=np.float64) / 1e6
        work = rows.sum(axis=1)
        worst_at = int(work.argmax())
        return {
            **details,
            "seconds": round(self.elapsed, 2),
            "frames": len(rows),
            "ticks": self.ticks,
            "focus_changes": self.focus_changes,
            "mouse_moves": self.mouse_moves,
            "work_ms": summarize(work),
            "events_ms": summarize(rows[:, 0]),
            "logic_ms": summarize(rows[:, 1]),
            "draw_ms": summarize(rows[:, 2]),
            "gpu_wait_ms": summarize(rows[:, 3]),
            "worst_frame": {
                "index": worst_at,
                "events_logic_draw_gpu_ms": [round(v, 3) for v in rows[worst_at].tolist()],
            },
            "frames_over_limit": int((work >= LIMIT_MS).sum()),
            "warmup_worst_ms": round(float(np.array(self.warmup).sum(axis=1).max()) / 1e6, 3),
            "passed": bool(work.max() < LIMIT_MS),
        }


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
