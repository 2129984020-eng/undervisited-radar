# Undervisited Radar

Deterministic Python 3.13 forecaster for the make.fun **Undervisited Radar: Rank the Next Roblox Breakout** competition.

## Overview

For each input snapshot (`/input/<id>.in`), `main.py` ranks up to 10 eligible Roblox games (`visits < 25,000`) predicted to cross 100,000 total visits within the following 30 days, and writes `{"ranked": [...]}` to `/output/<id>.out`.

The scoring pipeline uses only the Python standard library:
- **Platform drift gate**: compares the mean total daily visits of the last 3 days against the first 3 days; outputs an empty list when `drift < 1.08` (no-breakout week signal) and adapts list length (`3`, `6`, or `10`) to market heat.
- **Robust level & momentum**: computes median-based current level (last up to 7 active days), half-window growth (`g7`), and short-term 3-day momentum (`r3`) to resist one-day spikes.
- **Decay penalties**: down-weights games fading in `r3` (or `g7` for 3–5 day launches) as well as monotonic post-spike drops inside the last 4 days.
- **Engagement quality & launch gate**: adjusts scores with relative favorite rate and average session length, and filters very new launches (`days_since_release <= 7`) lacking strong retention signals.
- **Deterministic tie-breaking**: sorts by descending score, then ascending game ID.

## Usage

Run directly with Python 3.13 (uses `/input` and `/output` by default):

```bash
python main.py
```

For local testing, override the input and output directories via environment variables:

```bash
MAKEFUN_INPUT_DIR=/path/to/in MAKEFUN_OUTPUT_DIR=/path/to/out python main.py
```
