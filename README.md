# FPL Initial Team Selection

Lightweight pipeline for picking an initial 15-player squad for [Fantasy Premier League](https://fantasy.premierleague.com/), based on current ownership stats across the FPL playerbase.

## How it works

1. **Scrape** (`src/scraper.py`) — pulls players, teams, fixtures, and gameweeks from the FPL API into `data/original/*.json`.
2. **Clean** (`src/data_cleaning.py`) — filters each file down to the fields the selector needs, into `data/filtered_*.json`.
3. **Select** (`src/selector.py`) — randomly generates valid 15-player squads (2 GK / 5 DEF / 5 MID / 3 FWD, £100.0m budget, max 3 players per club) in parallel, and keeps the one that scores best on an ownership metric.

**Default metric** = *arithmetic mean* of squad ownership%. Other options (set `SELECTED_METRIC` in `src/selector.py`): `harmonic_mean` (penalizes low-ownership players more heavily, for a more balanced squad), `geometric_mean`, `median`, `total_ownership`.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

No manual environment setup needed — the pipeline script creates a `.venv` via uv and installs dependencies (`requests`, `numpy`) automatically.

## Usage

```shell
./initial_team_pipeline.sh
```

This runs all three stages in order and prints the selected squad (with captain/vice-captain) at the end.

## Output

- `data/original/` — raw API responses (players, teams, fixtures, gameweeks)
- `data/filtered_*.json` — cleaned intermediate data
- `data/best_ownership_team_parallel.json` — the selected squad

## Configuration

Tunable constants at the top of `src/selector.py`:

| Constant | Default | Meaning |
|---|---|---|
| `FILTER_PERCENTILE` | 25 | Drops the bottom X% of players by ownership before searching, for speed |
| `NUM_THREADS` | 4 | Parallel threads for squad generation |
| `NUM_TEAMS` | 1,000,000 | Number of random squads to sample |
| `SELECTED_METRIC` | `arithmetic_mean` | Ownership metric to optimize (see options above) |

`src/variables.py` holds the season config (`CURRENT_SEASON`, `ALL_SEASONS`) used when cleaning historical data.
