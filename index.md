---
layout: default
title: RSVCUK Ranking Calculator
---

# RSVCUK Ranking Calculator

The RSVCUK Ranking Calculator is a desktop application for recording sailing
events, calculating crew points, and publishing a national leaderboard.

## Features

- Add and save sailing events
- Record crews and finishing positions
- Assign Grade 1, Grade 2, or Grade 3 event points
- Automatically combine results across the rolling 24-month ranking period
- Display and export national rankings
- Export rankings as CSV or PDF
- Publish rankings as a portable JSON document

## Scoring

The points for a finishing position are calculated with:

```text
Points = E * (N - P + 1) / N
```

- `E` is the starting points for the event grade
- `N` is the number of competitors
- `P` is the finishing position
- Results are rounded to the nearest whole number

## Source and downloads

- [View the source code](https://github.com/tobiasrowen/RSVCUK-ranking)
- [Download the latest release](https://github.com/tobiasrowen/RSVCUK-ranking/releases)
- [Report an issue](https://github.com/tobiasrowen/RSVCUK-ranking/issues)

## Running from source

Requires Python 3 and Tkinter.

```bash
python GUI.py
```
