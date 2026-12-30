import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

import api
from parser import ScoutRequest
from request import create_request, apply_parser_output


class TestScoutIQAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(api.app)

    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIsInstance(data["latest_season"], int)
        self.assertGreater(data["eligible_players"], 1000)

    def test_roles(self):
        resp = self.client.get("/roles")
        self.assertEqual(resp.status_code, 200)
        roles = resp.json()["roles"]
        self.assertEqual(len(roles), 11)
        first = roles[0]
        for key in ("id", "label", "position", "max_age", "default_priorities"):
            self.assertIn(key, first)

    def test_cors_header_for_local_frontend(self):
        resp = self.client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_players_search_and_detail(self):
        search = self.client.get("/players/search", params={"q": "Pedri", "limit": 5})
        self.assertEqual(search.status_code, 200)
        body = search.json()
        self.assertGreaterEqual(body["count"], 1)
        player = body["players"][0]
        self.assertIn("id", player)
        self.assertIsInstance(player["id"], int)

        detail = self.client.get(f"/players/{player['id']}")
        self.assertEqual(detail.status_code, 200)
        d = detail.json()
        self.assertEqual(d["id"], player["id"])
        self.assertIn("stats", d)
        self.assertIn("season_history", d)
        # Ensure strict JSON (no NaN/Infinity tokens)
        json.dumps(d, allow_nan=False)

    def test_players_search_disambiguates_shared_names(self):
        resp = self.client.get("/players/search", params={"q": "David López"})
        self.assertEqual(resp.status_code, 200)
        players = resp.json()["players"]
        ids = {p["id"] for p in players}
        self.assertGreaterEqual(len(ids), 2)

    def test_player_not_found(self):
        resp = self.client.get("/players/999999999")
        self.assertEqual(resp.status_code, 404)

    def test_scout_role_search_null_similarity_fields(self):
        parsed = ScoutRequest(role="striker")
        req = apply_parser_output(create_request("striker"), parsed)
        with patch.object(api, "create_scout_request_from_text", return_value=(req, parsed)):
            resp = self.client.post("/scout", json={"request": "Find a striker"})

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        json.dumps(data, allow_nan=False)
        self.assertEqual(data["search_mode"], "role_search")
        self.assertIsNone(data["reference_player"])
        self.assertGreater(data["count"], 0)
        top = data["rankings"][0]
        self.assertIsNotNone(top["id"])
        self.assertTrue(top["nation"])
        self.assertTrue(top["born"])
        scores = top["scores"]
        self.assertIsNotNone(scores["overall"])
        self.assertIsNotNone(scores["role_fit"])
        self.assertIsNotNone(scores["quality_score"])
        self.assertIsNotNone(scores["suitability_score"])
        # Inapplicable similarity scores must be null, never 0
        self.assertIsNone(scores["style_similarity"])
        self.assertIsNone(scores["reference_cosine"])
        self.assertIsNone(scores["reference_season"])

    def test_scout_with_reference_player_returns_similarity_scores(self):
        parsed = ScoutRequest(
            role="defensive_midfielder",
            player_reference="Rodri",
            search_mode="replacement",
        )
        req = apply_parser_output(create_request("defensive_midfielder"), parsed)
        with patch.object(api, "create_scout_request_from_text", return_value=(req, parsed)):
            resp = self.client.post("/scout", json={"request": "Replace Rodri"})

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        json.dumps(data, allow_nan=False)
        self.assertEqual(data["search_mode"], "replacement")
        self.assertIsNotNone(data["reference_player"])
        self.assertIsInstance(data["reference_player"]["id"], int)
        self.assertEqual(data["reference_player"]["player"], "Rodri")
        reference = api.resolve_reference_player(parsed.player_reference, api.all_seasons_df)
        self.assertEqual(data["reference_player"]["nation"], reference.nation)
        self.assertEqual(data["reference_player"]["born"], reference.born)
        scores = data["rankings"][0]["scores"]
        self.assertIsNotNone(scores["style_similarity"])
        self.assertIsNotNone(scores["reference_cosine"])
        self.assertIsNotNone(scores["reference_season"])

    def test_scout_error_responses(self):
        # Missing reference -> 404
        parsed_missing = ScoutRequest(role="striker", player_reference="No Such Player XYZ")
        req_missing = apply_parser_output(create_request("striker"), parsed_missing)
        with patch.object(api, "create_scout_request_from_text", return_value=(req_missing, parsed_missing)):
            resp = self.client.post("/scout", json={"request": "Replace No Such Player XYZ"})
        self.assertEqual(resp.status_code, 404)

        # Ambiguous reference -> 409
        parsed_ambig = ScoutRequest(role="centre_back", player_reference="David López")
        req_ambig = apply_parser_output(create_request("centre_back"), parsed_ambig)
        with patch.object(api, "create_scout_request_from_text", return_value=(req_ambig, parsed_ambig)):
            resp = self.client.post("/scout", json={"request": "Replace David López"})
        self.assertEqual(resp.status_code, 409)

        # Gemini/parser failure -> 502 without leaking internals
        with patch.object(api, "create_scout_request_from_text", side_effect=RuntimeError("boom")):
            resp = self.client.post("/scout", json={"request": "Find a midfielder"})
        self.assertEqual(resp.status_code, 502)
        self.assertIn("AI parser", resp.json()["detail"])

        # Whitespace-only request -> 400
        resp = self.client.post("/scout", json={"request": "   "})
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
