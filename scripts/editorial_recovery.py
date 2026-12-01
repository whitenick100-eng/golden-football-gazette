#!/usr/bin/env python3
"""Fail-closed recovery: only structurally verified, unchanged public sports snapshots."""
import datetime as dt
from zoneinfo import ZoneInfo
from verified_data_guard import DATA, PRIOR, ROOT, FEEDS, read_json, valid, age_hours, store_json

def recover():
    now = dt.datetime.now(dt.timezone.utc)
    editorial = read_json(ROOT / "editorial/latest.json")
    if not editorial or editorial.get("editorialStatus") != "owner-approved-on-merge":
        raise ValueError("No approved editorial")
    if editorial.get("date") != now.astimezone(ZoneInfo("America/New_York")).date().isoformat():
        raise ValueError("No current editorial")
    if not isinstance(editorial.get("body"), str) or not editorial["body"].strip():
        raise ValueError("Missing editorial body")
    for name, cfg in FEEDS.items():
        prior = read_json(PRIOR / name)
        current = read_json(DATA / name)
        if cfg["critical"]:
            if not valid(name, prior, now)[0] or not valid(name, current, now)[0]:
                raise ValueError("Missing verified critical snapshot: " + name)
            # Never replace a newer candidate with an older backup.
            if current != prior:
                raise ValueError("Critical snapshot changed; recovery refused: " + name)
            print("::warning::Editorial recovery retains historical " + name +
                  " at " + str(round(age_hours(name, prior, now), 1)) + " hours old")
        elif current is not None and not valid(name, current, now)[0]:
            raise ValueError("Invalid optional snapshot: " + name)
    print("Editorial recovery validated; original source timestamps retained.")

if __name__ == "__main__":
    recover()
