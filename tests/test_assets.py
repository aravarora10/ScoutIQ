"""Offline checks for local player imagery and pilot identity safeguards."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import api
import fetch_player_photos_pilot as pilot

PUBLIC = ROOT / "frontend/public"


def metadata(name):
    return json.loads((ROOT / "data/metadata" / name).read_text())


class AssetTests(unittest.TestCase):
    def test_eligible_flags(self):
        nations = metadata("nations_meta.json")
        for code in api.latest_df["nation"].dropna().unique():
            self.assertTrue((PUBLIC / "flags" / (nations[code]["flag_code"] + ".svg")).is_file())
        for code, suffix in zip(["ENG", "SCO", "WAL", "NIR"], ["eng", "sct", "wls", "nir"]):
            self.assertEqual(nations[code]["flag_code"], "gb-" + suffix)

    @unittest.skipUnless((ROOT / "data/metadata/pilot_50_report.json").is_file(), "Private asset inventory absent")
    def test_pilot_files_and_credits(self):
        report = metadata("pilot_50_report.json")
        photos = metadata("players_meta.json")["players"]
        records = report["records"]
        self.assertEqual(len({r["ss_player_id"] for r in records}), 50)
        self.assertEqual(len({r["league"] for r in records}), 5)
        self.assertEqual({r["ss_player_id"] for r in records if r["status"] == "matched_with_image"}, set(photos))
        for r in records:
            pid = r["ss_player_id"]
            if pid not in photos:
                continue
            photo = photos[pid]
            self.assertEqual(api._IDENTITIES[r["player"], r["team"]], (int(pid), photo["nation"], photo["born"]))
            self.assertEqual(photo["player"], r["player"])
            self.assertTrue(photo["external_ids"]["wikidata_qid"])
            self.assertTrue(photo["attribution"])
            self.assertTrue(photo["license_url"].startswith("https://creativecommons.org/"))
            self.assertTrue(photo["source_page_url"].startswith("https://commons.wikimedia.org/wiki/File:"))
            self.assertIn(photo["image_url"], [f"/photos/{pid}.jpg", f"/photos/{pid}.png"])
            self.assertTrue((ROOT / "data/pilot-assets" / photo["image_url"][1:]).is_file())

    @unittest.skipUnless((ROOT / "data/metadata/clubs_meta.json").is_file(), "Private asset inventory absent")
    def test_crest_sources(self):
        for club in metadata("clubs_meta.json").values():
            if club["crest_url"]:
                self.assertEqual(club["crest_url"], f"/crests/{club['slug']}.png")
                self.assertTrue((PUBLIC / club["crest_url"][1:]).is_file())
                self.assertTrue(club["source"].startswith("https://commons.wikimedia.org/wiki/File:"))
                self.assertTrue(club["license"])

    def test_identity_gate(self):
        search = {"search": [{"id": "Q1"}]}
        for year, country in [(1999, "England"), (2000, ""), (2000, "New England")]:
            binding = {"item": {"value": "Q1"}, "itemLabel": {"value": "Example Player"},
                       "dob": {"value": f"{year}-01-01"}, "countryLabel": {"value": country}}
            with patch.object(pilot, "http_get_json", side_effect=[search, {"results": {"bindings": [binding]}}]):
                match, _ = pilot.match_wikidata_player("Example Player", 2000, "ENG", {})
                self.assertIsNone(match)

    @unittest.skipUnless((ROOT / "data/metadata/batch250.json").is_file(), "Private asset inventory absent")
    def test_batch_review_and_license_gate(self):
        import hashlib
        import collect_assets
        batch = metadata("batch250.json")
        index = metadata("photo_index.json")
        self.assertEqual(len(batch), 250)
        self.assertEqual(set(index), {k for k, r in batch.items() if r["status"] == "approved"})
        self.assertEqual({p.name for p in (PUBLIC / "photos").glob("*.webp")},
                         {Path(p["image_url"]).name for p in index.values()})
        self.assertTrue(set(collect_assets.PICKS[:7]) <= {batch[k]["player"] for k in index})
        for key, photo in index.items():
            row = batch[key]
            self.assertEqual(len(row["candidates"]), 1)
            self.assertTrue(collect_assets.reusable(row["asset"]))
            self.assertTrue(photo["modification"])
            self.assertEqual(photo["license_url"], row["asset"]["license_url"])
            self.assertEqual(row["visual_review"]["sha256"], row["sha256"])
            self.assertEqual(key, "|".join(map(str, (
                api._IDENTITIES[row["player"], row["team"]][0],
                row["born"], row["nation"], row["player"]))))
            content = (PUBLIC / photo["image_url"][1:]).read_bytes()
            self.assertEqual(content[8:12], b"WEBP")
            self.assertEqual(hashlib.sha256(content).hexdigest(), row["sha256"])

    def test_asset_collision_and_transliteration(self):
        from collect_assets import key, norm
        rows = api.latest_df.dropna(subset=["ss_player_id"])
        # Transfers can create several club rows for the same person.
        rows = rows.drop_duplicates(['ss_player_id', 'player', 'nation', 'born'])
        shared = rows[rows.ss_player_id.duplicated(keep=False)]
        self.assertFalse(shared.empty)
        for _, group in shared.groupby("ss_player_id"):
            self.assertEqual(len({key(r) for r in group.itertuples()}), len(group))
        self.assertEqual(norm("Đorđe Petrović"), norm("Djordje Petrovic"))

    @unittest.skipUnless((ROOT / "data/metadata/club_audit.json").is_file(), "Private asset inventory absent")
    def test_full_crest_audit(self):
        audit = metadata("club_audit.json")
        clubs = metadata("clubs_meta.json")
        self.assertEqual(set(audit), set(api.latest_df.team))
        for team, entry in audit.items():
            self.assertTrue(entry["copyright"] and entry["trademark"] and entry["qid"])
            if entry["status"] != "approved":
                self.assertIsNone(clubs[team]["crest_url"])
