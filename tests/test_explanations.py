import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import api
from explanations import component_details, measure, requested_stats
from parser import ScoutRequest
from request import apply_parser_output, create_request
from scout import STAT_COLUMN_MAP, _blend_components, scout_players


class ExplanationTests(unittest.TestCase):
    def search(self, **kwargs):
        parsed = ScoutRequest(**kwargs)
        request = apply_parser_output(create_request(parsed.role), parsed)
        with patch.object(api, "create_scout_request_from_text", return_value=(request, parsed)) as parse:
            response = api.scout(api.ScoutInput(request="local fixture"))
        parse.assert_called_once()
        json.dumps(response, allow_nan=False)
        for item in response["rankings"]:
            parts = item["components"]
            adjustment = item["position_adjustment"]
            self.assertAlmostEqual(adjustment["base_points"] + adjustment["delta_points"],
                                   item["scout_score"] * 100)
            self.assertAlmostEqual(sum(v["weight"] for v in parts.values()), 1)
            self.assertAlmostEqual(sum(v["points"] for v in parts.values()), item["scout_score"] * 100)
            for part in parts.values():
                self.assertAlmostEqual(part["points"], part["weight"] * part["value"] * 100 * item["position_adjustment"]["factor"])
        return response

    def test_de_bruyne_assists_ranking(self):
        data = self.search(role="creative_midfielder", search_mode="stylistic",
                           max_age=27, player_reference="Kevin De Bruyne", statistical_filters={"min_assists": 8})
        self.assertEqual(data["explanation"]["filters"], {"ss_assists": {"min": 8}})
        self.assertEqual(data["explanation"]["pool_size"], 18)
        ref = api.resolve_reference_player("Kevin De Bruyne", api.all_seasons_df)
        self.assertEqual(data["reference_player"]["stats"]["ss_assists"], ref.ss_assists)
        top = data["rankings"][:3]
        self.assertEqual([(p["player"], round(p["scout_score"] * 100)) for p in top],
                         [("Arda Güler", 89), ("Federico Dimarco", 86), ("Michael Olise", 84)])
        for player in top:
            row = api.latest_df.loc[api.latest_df.ss_player_id == player["id"]].iloc[0]
            self.assertEqual(player["stats"]["ss_assists"], row.ss_assists)
        for player in data["rankings"]:
            self.assertGreaterEqual(player["stats"]["ss_assists"], 8)
            self.assertEqual(player["season"], 2526)
            self.assertEqual(player["minutes"], player["stats"]["minutes"])
            self.assertEqual(player["components"]["style_similarity"]["weight"], .55)
            self.assertNotIn("trait_fit", player["components"])
            self.assertIn(player["evidence"]["closest"], data["reference_player"]["stats"])
        self.assertEqual(top[0]["evidence"]["strength"]["key"], "xa_p90")
        self.assertIn("difference", top[0]["evidence"])

    def test_historical_reference_uses_its_own_season(self):
        historical = api.all_seasons_df[
            ~api.all_seasons_df.player.isin(api.latest_df.player)
            & api.all_seasons_df.pos.str.contains("MF")
        ].drop_duplicates("player", keep=False).iloc[0]
        data = self.search(role="creative_midfielder", player_reference=historical.player,
                           search_mode="stylistic")
        ref = data["reference_player"]
        self.assertEqual(ref["season"], historical.season)
        self.assertEqual(ref["stats"]["minutes"], historical.minutes)
        self.assertTrue(data["rankings"])
        for item in data["rankings"]:
            self.assertEqual(item["scores"]["reference_season"], historical.season)
            self.assertGreater(item["season"], historical.season)

    def test_all_bounds_including_zero_and_distinct_tackles(self):
        filters = {f"{side}_{stat}": val for stat in STAT_COLUMN_MAP
                   for side, val in [("min", 0), ("max", 100)]}
        required, _ = requested_stats({"statistical_filters": filters}, {})
        self.assertEqual(len(required), len(STAT_COLUMN_MAP))
        self.assertEqual(required["tackles_p90"], {"min": 0, "max": 100})
        self.assertNotIn("tackles_won_p90", required)
        self.assertTrue({"ss_goals", "ss_assists", "minutes", "goals_p90"} <= required.keys())
        self.assertIsNone(measure({"minutes": float("nan")}, "minutes"))

    def test_role_search_and_priorities(self):
        data = self.search(role="striker", statistical_filters={"min_minutes": 900, "min_goals": 3})
        self.assertEqual(set(data["rankings"][0]["components"]), {"role_fit"})
        self.assertEqual(data["explanation"]["filters"]["minutes"]["min"], 900)
        self.assertNotIn("closest", data["rankings"][0]["evidence"])
        data = self.search(role="creative_midfielder", trait_adjustments={"ball_carrying": 1},
                           priority_adjustments={"passing": .2})
        self.assertEqual(data["explanation"]["highlights"],
                         ["successful_dribbles_p90", "ss_accuratePassesPercentage"])
        self.assertEqual(data["rankings"][0]["components"]["trait_fit"]["weight"], .3)

    def test_replacement_with_traits(self):
        data = self.search(role="defensive_midfielder", search_mode="replacement", player_reference="Rodri",
                           trait_adjustments={"defensive_duels": 1})
        first = data["rankings"][0]
        self.assertAlmostEqual(first["components"]["style_similarity"]["weight"], .30)
        self.assertAlmostEqual(first["components"]["trait_fit"]["weight"], .15)
        self.assertEqual(first["scores"]["trait_fit"], first["components"]["trait_fit"]["value"])

    def test_redistribution_and_median(self):
        index = pd.RangeIndex(3)
        parts = {"a": pd.Series([0., None, 1.]), "b": pd.Series([float("nan")] * 3)}
        trace = {}
        score = _blend_components(parts, {"a": .3, "b": .7}, index, trace=trace)
        self.assertEqual(score.tolist(), [0, .5, 1])
        self.assertEqual(component_details(trace, 1),
                         {"a": {"value": .5, "points": 50., "weight": 1., "imputed": True}})

    def test_trace_does_not_change_rankings(self):
        for role in api.role_profiles:
            req = create_request(role)
            expected = scout_players(req)
            trace = {}
            pd.testing.assert_frame_equal(expected, scout_players(req, trace=trace))

class WideSearchTests(unittest.TestCase):
    def test_salah_criteria_and_contributions(self):
        import parser
        for role in ('inside_forward', 'winger'):
            parsed = ScoutRequest(role=role, player_reference='Mohamed Salah',
                                  search_mode='stylistic', max_age=27,
                                  statistical_filters={'min_minutes': 1000},
                                  trait_adjustments={'finishing': 1, 'chance_creation': 1, 'ball_carrying': 1})
            with patch.object(parser, '_parse', return_value=parsed):
                result = api.scout(api.ScoutInput(request='Left-footed right winger like Mohamed Salah under 28 with finishing, chance creation, ball carrying and at least 1,000 minutes'))
            self.assertTrue(result['explanation']['includes_wide_midfielders'])
            self.assertEqual(result['resolved_criteria']['preferred_foot'], 'Left')
            self.assertIn('Wing side', str(result['parsed_request']['unsupported_requirements']))
            self.assertIn('Michael Olise', [p['player'] for p in result['rankings']])
            for item in result['rankings']:
                self.assertEqual(item['preferred_foot'], 'Left')
                self.assertGreaterEqual(item['minutes'], 1000)
                self.assertLess(item['age'], 28)
                self.assertAlmostEqual(sum(c['points'] for c in item['components'].values()),
                                       item['scout_score'] * 100)

    def test_explicit_foot_and_unsupported_fields(self):
        import parser
        for text, foot, warning in [
            ('right footed winger', 'Right', False),
            ('left‑footed RW', 'Left', True),
            ('preferred foot: right', 'Right', False),
            ('right-winger', None, True),
            ('two-footed winger', None, True),
            ('not left-footed', None, True),
        ]:
            with patch.object(parser, '_parse', return_value=ScoutRequest(role='winger')):
                parsed = parser.parse_scouting_request(text)
            self.assertEqual(parsed.preferred_foot, foot)
            self.assertEqual(bool(parsed.unsupported_requirements), warning)
        parsed = ScoutRequest(role='winger', wing_side='right',
                              statistical_filters={'min_crosses': 2}, unsupported_requirements=['La Liga'])
        self.assertEqual(parsed.unsupported_requirements, ['La Liga', 'wing side = right', 'min crosses = 2'])
