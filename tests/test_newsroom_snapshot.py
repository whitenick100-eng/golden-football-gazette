import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import newsroom_snapshot as n

class NewsroomSnapshotTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        (self.root / "data").mkdir()
        self.stamp = dt.datetime.now(dt.timezone.utc).isoformat()
        self.league = {"leagueId": n.LEAGUE, "season": n.SEASON, "fetchedAt": self.stamp,
                       "currentMatchupPeriod": 15, "source": "ESPN public fantasy API",
                       "standings": [{"teamId": i, "name": "Team " + str(i), "wins": 8, "losses": 6,
                                      "logo": "https://example.org/private", "ownerId": "not-for-log"} for i in range(1, 11)],
                       "matchups": [{"id": 1, "week": 15, "winner": "UNDECIDED",
                                     "home": {"teamId": 1, "name": "Team 1", "points": 42, "projectedPoints": 133},
                                     "away": {"teamId": 2, "name": "Team 2", "points": 40, "projectedPoints": 120}}],
                       "privateField": "never copied"}
    def write(self, name, doc):
        (self.root / "data" / name).write_text(json.dumps(doc), encoding="utf-8")
    def test_public_projection_preserves_facts_and_excludes_extras(self):
        self.write("league.json", self.league)
        out = n.snapshot(self.root)
        league = out["feeds"]["league"]["data"]
        self.assertEqual(league["fetchedAt"], self.stamp)
        self.assertEqual(league["matchups"][0]["winner"], "UNDECIDED")
        self.assertEqual(league["matchups"][0]["home"]["projectedPoints"], 133)
        self.assertNotIn("ownerId", json.dumps(out))
        self.assertNotIn("logo", json.dumps(out))
        self.assertNotIn("privateField", json.dumps(out))
        self.assertEqual(out["feeds"]["nfl"]["status"], "unavailable")
    def test_wrong_league_missing_teams_or_controls_fail_closed(self):
        for patch in ({"leagueId": "wrong"}, {"standings": []}, {"fetchedAt": "bad"}):
            self.write("league.json", {**self.league, **patch})
            self.assertEqual(n.snapshot(self.root)["feeds"]["league"]["status"], "unavailable")
        self.league["standings"][0]["name"] = "bad\nname"
        self.write("league.json", self.league)
        self.assertEqual(n.snapshot(self.root)["feeds"]["league"]["status"], "unavailable")
    def test_old_ranking_preserves_timestamp_and_week(self):
        old = "2026-12-22T12:00:00+00:00"
        self.write("top-performers.json", {"leagueId": n.LEAGUE, "season": n.SEASON, "week": 14,
                   "fetchedAt": old, "players": [{"name": str(i), "points": 20} for i in range(5)]})
        data = n.snapshot(self.root)["feeds"]["topPerformers"]["data"]
        self.assertEqual((data["week"], data["fetchedAt"]), (14, old))
    def test_nfl_snapshot_preserves_final_and_forecast(self):
        self.write("nfl-week.json", {"season": n.SEASON, "week": 17, "fetchedAt": self.stamp,
            "games": [{"id": "x", "completed": True, "statusType": "post",
                       "home": {"name": "A", "score": "21"}, "away": {"name": "B", "score": "7"},
                       "weather": {"forecast": True, "source": "Open-Meteo"}}]})
        game = n.snapshot(self.root)["feeds"]["nfl"]["data"]["games"][0]
        self.assertTrue(game["completed"])
        self.assertEqual(game["home"]["score"], "21")
        self.assertTrue(game["weather"]["forecast"])

if __name__ == "__main__":
    unittest.main()
