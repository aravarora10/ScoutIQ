"""Local end-to-end checks with the model boundary stubbed."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import api
import parser
from constraints import ConstraintError, named_role
from request import role_profiles


class GroundingTests(unittest.TestCase):
    def search(self, text, **values):
        model = parser.ScoutRequest(role='creative_midfielder', max_age=25, **values)
        with patch.object(parser, '_parse', return_value=model):
            return api.scout(api.ScoutInput(request=text))

    def test_casemiro(self):
        data = self.search('Find a defensive midfielder like Casemiro who also creates lots '
                           'of chances and scores 15 goals a season.', player_reference='Casemiro',
                           trait_adjustments={'chance_creation': 1})
        req = data['resolved_criteria']
        self.assertEqual(req['age'], {'min': None, 'max': None})
        self.assertEqual(req['statistical_filters'], {'min_goals': 15})
        self.assertEqual(req['role'], 'defensive_midfielder')
        self.assertEqual(data['count'], 0)
        self.assertIn('defensive midfielder', data['explanation']['notice'])
        self.assertEqual(data['reference_player']['stats']['ss_goals'], 9)

    def test_pedri(self):
        data = self.search('Find me a deep-lying playmaker similar to Pedri, under 28, '
                           'with at least 5 assists and 1,500 minutes.', player_reference='Pedri')
        self.assertEqual(data['resolved_criteria']['role'], 'deep_lying_playmaker')
        self.assertEqual(data['search_mode'], 'stylistic')
        self.assertGreater(data['count'], 0)
        for row in data['rankings']:
            self.assertLess(row['age'], 28)
            self.assertGreaterEqual(row['stats']['ss_assists'], 5)
            self.assertGreaterEqual(row['minutes'], 1500)
            self.assertAlmostEqual(sum(c['points'] for c in row['components'].values()),
                                   row['scout_score'] * 100)

    def test_pure_style(self):
        data = self.search('Someone like Pedri', player_reference='Pedri')
        self.assertFalse(data['resolved_criteria']['explicit_role'])
        self.assertGreater(data['explanation']['pool_size'], 900)

    def test_role_names(self):
        for role in role_profiles:
            self.assertEqual(named_role(role.replace('_', '-')), role)

    def test_unrequested_limits(self):
        parsed = parser.check_requirements(parser.ScoutRequest(
            role='striker', preferred_foot='Left', min_age=20, age_preference='young',
            statistical_filters={'min_goals': 8}), 'a striker for 2025/26')
        self.assertIsNone(parsed.min_age)
        self.assertIsNone(parsed.preferred_foot)
        self.assertEqual(parsed.age_preference, 'any')
        self.assertFalse(parsed.statistical_filters.model_dump(exclude_none=True))

    def test_minutes_not_season(self):
        parsed = parser.check_requirements(parser.ScoutRequest(role='winger'),
                                           '2025/26 winger with at least 2,526 minutes')
        self.assertEqual(parsed.statistical_filters.min_minutes, 2526)

    def test_limits(self):
        parsed = parser.check_requirements(parser.ScoutRequest(role='striker'),
            'over 20, under 28 with exactly eight assists, 0.3 goals per 90 and at most 2 key passes /90')
        self.assertEqual((parsed.min_age, parsed.max_age), (21, 27))
        self.assertEqual(parsed.statistical_filters.model_dump(exclude_none=True), {
            'min_assists': 8, 'max_assists': 8, 'min_goals_p90': .3, 'max_key_passes_p90': 2})

    def test_conflicts(self):
        for text in ('under 22 and over 25', 'striker or winger', 'at most 500 minutes',
                     'at least 5 assists and at most 3 assists', 'not a striker',
                     'at least 5 assists per 90', 'at least 3 crosses', 'like Pedri', '5 goals per game'):
            with self.subTest(text=text), self.assertRaises(ConstraintError):
                parser.check_requirements(parser.ScoutRequest(role='striker'), text)

    def test_clarification_response(self):
        with self.assertRaises(api.HTTPException) as caught:
            self.search('under 22 and over 25')
        self.assertEqual(caught.exception.status_code, 400)
