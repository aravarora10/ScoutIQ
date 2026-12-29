import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import parser as p


class ParserLatencyTests(unittest.TestCase):
    def setUp(self):
        p._parse.cache_clear()
        self.addCleanup(p._parse.cache_clear)
        patcher = patch.object(p.client.models, "generate_content")
        self.generate = patcher.start()
        self.addCleanup(patcher.stop)
        self.response = SimpleNamespace(parsed=p.ScoutRequest(
            role="defensive_midfielder", player_reference="Rodri",
            search_mode="replacement", statistical_filters={"min_assists": 8},
        ))

    @patch.dict(p.os.environ)
    def test_model_override_separates_cached_parses(self):
        self.generate.return_value = self.response
        p.os.environ.pop("GEMINI_MODEL", None)
        for model in (None, "gemini-3.8-flash", " "):
            if model is not None:
                p.os.environ["GEMINI_MODEL"] = model
            p.parse_scouting_request("Replace Rodri")
        self.assertEqual([call.kwargs["model"] for call in self.generate.call_args_list],
                         ["gemini-3.1-flash-lite", "gemini-3.8-flash"])
        config = self.generate.call_args_list[0].kwargs["config"]
        self.assertIs(config["response_schema"], p.ScoutRequest)
        self.assertNotIn("thinking_config", config)

    def test_cache_is_bounded_and_isolated(self):
        self.generate.return_value = self.response
        query = "Replace Rodri with a midfielder with at least 8 assists"
        parsed = p.parse_scouting_request(query)
        parsed.statistical_filters.min_assists = None
        again = p.parse_scouting_request(query)
        self.assertEqual(again.statistical_filters.min_assists, 8)
        self.assertEqual(again.player_reference, "Rodri")
        self.generate.assert_called_once()
        self.assertEqual(p._parse.cache_info().maxsize, 128)
        timeout = self.generate.call_args.kwargs["config"]["http_options"]["timeout"]
        self.assertTrue(0 < timeout <= 8000)

    @patch.object(p.time, "sleep")
    def test_transient_retry_only_once(self, sleep):
        self.generate.side_effect = p.errors.ServerError(503, {})
        with self.assertRaises(p.errors.ServerError):
            p.parse_scouting_request("test")
        self.assertEqual(self.generate.call_count, 2)
        sleep.assert_called_once()
        self.assertEqual(p._parse.cache_info().currsize, 0)

    def test_no_retry_or_cache_on_invalid_response_or_quota(self):
        self.generate.side_effect = [SimpleNamespace(parsed=None),
                                     p.errors.ClientError(429, {}), self.response]
        for error in (ValueError, p.errors.ClientError):
            with self.assertRaises(error):
                p.parse_scouting_request("test")
        self.assertEqual(p.parse_scouting_request("test").role, "defensive_midfielder")

    @patch.object(p, "PARSE_SECONDS", 0.05)
    def test_stalled_transport(self):
        def stall(**kwargs):
            time.sleep(0.3)
            return self.response
        self.generate.side_effect = stall
        start = time.monotonic()
        with self.assertRaises(p.FutureTimeout):
            p.parse_scouting_request("test")
        self.assertLess(time.monotonic() - start, 0.25)
        self.generate.assert_called_once()
