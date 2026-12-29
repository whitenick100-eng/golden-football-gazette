#!/usr/bin/env python3
"""Print a bounded, public-only editorial fallback from the approved Pages build."""
import datetime as dt
import json
import math
from pathlib import Path

PREFIX = "GAZETTE_NEWSROOM_SNAPSHOT_V1 "
LEAGUE = "1413446022"
SEASON = 2026
ROOT = Path(__file__).resolve().parents[1]

def fields(row, keys):
    """Only approved scalar fields; never include URLs, owner IDs or raw objects."""
    if not isinstance(row, dict):
        raise ValueError("Expected an object")
    result = {}
    for key in keys.split():
        value = row.get(key)
        if value is None or type(value) in (bool, int):
            result[key] = value
        elif type(value) is float and math.isfinite(value):
            result[key] = value
        elif isinstance(value, str) and len(value) <= 160 and not any(ord(ch) < 32 for ch in value):
            result[key] = value
        else:
            raise ValueError("Unexpected scalar in public editorial field: " + key)
    return result

def load(public, name):
    path = public / "data" / name
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1_000_000:
        raise ValueError("No bounded approved feed")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("status") == "unavailable":
        raise ValueError("Feed unavailable")
    stamp = dt.datetime.fromisoformat(doc["fetchedAt"].replace("Z", "+00:00"))
    if stamp.tzinfo is None or stamp > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5):
        raise ValueError("Invalid source timestamp")
    return doc

def league_snapshot(doc):
    week = doc.get("currentMatchupPeriod")
    if str(doc.get("leagueId")) != LEAGUE or doc.get("season") != SEASON or type(week) is not int or not 1 <= week <= 22:
        raise ValueError("Unexpected league identity or week")
    standings = [fields(r, "teamId name wins losses ties pointsFor") for r in doc["standings"]]
    if len(standings) != 10 or len({r["teamId"] for r in standings}) != 10 or not all(type(r["teamId"]) is int and isinstance(r["name"], str) and r["name"].strip() for r in standings):
        raise ValueError("Incomplete verified team list")
    games = []
    for game in doc["matchups"]:
        if not isinstance(game, dict) or game.get("week") not in (week - 2, week - 1, week):
            continue
        row = fields(game, "id week playoffTierType winner")
        for side in ("home", "away"):
            row[side] = fields(game[side], "teamId name points projectedPoints")
        games.append(row)
    if len(games) > 30:
        raise ValueError("Unexpected matchup count")
    result = fields(doc, "leagueId season fetchedAt source standingsAsOf currentMatchupPeriod")
    result.update(standings=standings, matchups=games)
    settings = doc.get("playoffSettings")
    if isinstance(settings, dict):
        result["playoffSettings"] = fields(settings, "playoffTeamCount regularSeasonMatchupPeriods playoffSeedingRule source")
    return result

def nfl_snapshot(doc):
    if doc.get("season") != SEASON or type(doc.get("week")) is not int or not 1 <= doc["week"] <= 22:
        raise ValueError("Unexpected NFL identity")
    games = []
    for game in doc["games"]:
        row = fields(game, "id date status statusType completed venue city state indoor")
        for side in ("home", "away"):
            row[side] = fields(game[side], "name abbr record score")
        if isinstance(game.get("weather"), dict):
            row["weather"] = fields(game["weather"], "temperatureF precipitationChance source forecast")
        games.append(row)
    if not 1 <= len(games) <= 32:
        raise ValueError("Unexpected NFL game count")
    return {**fields(doc, "season week fetchedAt"), "games": games}

def leaders_snapshot(doc):
    if str(doc.get("leagueId")) != LEAGUE or doc.get("season") != SEASON or type(doc.get("week")) is not int or not 1 <= doc["week"] <= 22:
        raise ValueError("Unexpected leader identity")
    players = [fields(r, "name position fantasyTeam fantasyTeamId points") for r in doc["players"]]
    if len(players) != 5:
        raise ValueError("Incomplete ranking")
    return {**fields(doc, "leagueId season week fetchedAt source scope"), "players": players}

def snapshot(public):
    result = {"schema": 1, "leagueId": LEAGUE, "season": SEASON, "feeds": {}}
    for key, name, project in (
        ("league", "league.json", league_snapshot),
        ("nfl", "nfl-week.json", nfl_snapshot),
        ("topPerformers", "top-performers.json", leaders_snapshot),
    ):
        try:
            result["feeds"][key] = {"status": "available", "data": project(load(public, name))}
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            result["feeds"][key] = {"status": "unavailable"}
    return result

def main():
    # Single escaped JSON line, never raw ESPN/API responses; values are data.
    print(PREFIX + json.dumps(snapshot(ROOT / "public"), ensure_ascii=True, allow_nan=False, separators=(",", ":")))

if __name__ == "__main__":
    main()
