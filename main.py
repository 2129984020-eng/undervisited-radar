"""Undervisited Radar: rank under-25k-visit Roblox games likely to break out."""

from __future__ import annotations

import json
import os
from pathlib import Path
from statistics import median
from typing import Any

MAX_ELIGIBLE_VISITS = 25_000
MAX_PICKS = 10
DRIFT_SKIP_THRESHOLD = 1.08
DRIFT_VIRAL_THRESHOLD = 1.45
DRIFT_NORMAL_THRESHOLD = 1.28


def compute_platform_drift(games: list[dict[str, Any]]) -> float:
    """Compute platform-wide daily visit drift: mean(last 3 days) / mean(first 3 days)."""
    max_days = max((len(g.get("daily_visits") or []) for g in games), default=0)
    if max_days == 0:
        return 0.0

    daily_totals = [0] * max_days
    for game in games:
        dv = game.get("daily_visits") or []
        for idx, count in enumerate(dv):
            daily_totals[idx] += int(count)

    window = min(3, max_days)
    first_avg = sum(daily_totals[:window]) / window
    last_avg = sum(daily_totals[-window:]) / window
    if first_avg <= 0:
        return 2.0 if last_avg > 0 else 0.0
    return last_avg / first_avg


def pick_limit_for_drift(drift: float) -> int:
    """Choose the number of ranked picks based on platform drift."""
    if drift >= DRIFT_VIRAL_THRESHOLD:
        return 10
    if drift >= DRIFT_NORMAL_THRESHOLD:
        return 6
    return 3


def compute_decay(hist: list[int], g7: float) -> float:
    """Penalize games fading after launch or right after a one-day spike."""
    h = len(hist)
    decay = 1.0

    if h >= 6:
        prev3 = float(median(hist[-6:-3]))
        last3 = float(median(hist[-3:]))
        if prev3 > 0:
            r3 = last3 / prev3
        else:
            r3 = 2.0 if last3 > 0 else 1.0

        if r3 < 0.7:
            decay = 0.10
        elif r3 < 0.9:
            decay = 0.35
    elif h >= 3:
        if g7 < 0.7:
            decay = 0.10
        elif g7 < 0.9:
            decay = 0.35

    if h >= 4:
        tail = hist[-4:]
        peak_idx = max(range(len(tail)), key=lambda idx: tail[idx])
        peak_val = tail[peak_idx]
        after = tail[peak_idx:]
        if (
            peak_val > 0
            and len(after) >= 3
            and all(after[i] > after[i + 1] for i in range(len(after) - 1))
            and tail[-1] < 0.7 * peak_val
        ):
            decay = min(decay, 0.10)

    return decay


def rank_snapshot(snapshot: dict[str, Any]) -> list[str]:
    """Rank eligible games most likely to cross 100k visits in the next 30 days."""
    games = snapshot.get("games") or []
    if not games:
        return []

    drift = compute_platform_drift(games)
    if drift < DRIFT_SKIP_THRESHOLD:
        return []

    eligible: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for game in games:
        gid = game.get("id")
        raw_visits = game.get("visits")
        if not isinstance(gid, str) or gid in seen_ids or raw_visits is None:
            continue
        visits = int(raw_visits)
        if 0 <= visits < MAX_ELIGIBLE_VISITS:
            seen_ids.add(gid)
            eligible.append(game)

    if not eligible:
        return []

    fav_rates: list[float] = []
    sessions: list[float] = []
    for game in eligible:
        visits = max(0, int(game.get("visits") or 0))
        favorites = max(0, int(game.get("favorites") or 0))
        fav_rates.append(favorites / visits if visits > 0 else 0.0)
        sessions.append(max(0.0, float(game.get("avg_session_min") or 0.0)))

    med_fav = float(median(fav_rates))
    med_session = float(median(sessions))

    scored: list[tuple[float, str]] = []
    for game, fav_rate, session in zip(eligible, fav_rates, sessions):
        dv = [max(0, int(x)) for x in (game.get("daily_visits") or [])]
        raw_days = game.get("days_since_release")
        days_since_release = int(raw_days) if raw_days is not None else (len(dv) or 1)

        if days_since_release <= 7 and not (fav_rate >= 0.045 and session >= 10.0):
            continue

        h = min(len(dv), max(days_since_release, 0))
        if h == 0:
            continue
        hist = dv[-h:]

        level = float(median(hist[-7:]))

        if h < 2:
            g7 = 1.0
        else:
            mid = h // 2
            prev_med = float(median(hist[:mid]))
            curr_med = float(median(hist[mid:]))
            g7 = curr_med / prev_med if prev_med > 0 else 1.0

        decay = compute_decay(hist, g7)

        fav_rel = (fav_rate - med_fav) / med_fav if med_fav > 0 else 0.0
        sess_rel = (session - med_session) / med_session if med_session > 0 else 0.0
        q = 1.0 + 0.5 * fav_rel + 0.25 * sess_rel
        q = max(0.7, min(1.4, q))

        score = level * (max(g7, 1.0) ** 1.5) * q * decay
        scored.append((score, str(game["id"])))

    scored.sort(key=lambda item: (-item[0], item[1]))
    limit = min(pick_limit_for_drift(drift), MAX_PICKS)
    return [gid for _, gid in scored[:limit]]


def main() -> None:
    input_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR") or "/input")
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    in_files = sorted(
        p for p in input_dir.iterdir() if p.is_file() and p.suffix == ".in"
    )
    for in_path in in_files:
        with in_path.open("r", encoding="utf-8-sig") as f:
            snapshot = json.load(f)
        ranked = rank_snapshot(snapshot)
        out_path = output_dir / f"{in_path.stem}.out"
        payload = json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n"
        out_path.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    main()
