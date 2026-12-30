"""V1 calibration and supplementary position evidence, using only local data."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import scout
from compatibility import compatibility, position_evidence
from request import create_request, role_profiles


def ranked(req, **kwargs):
    trace = {}
    with contextlib.redirect_stdout(io.StringIO()):
        results = scout.scout_players(req, 3000, trace=trace, **kwargs)
    if 'trait_fit' in trace:
        results['trait_fit'] = trace['trait_fit'][1]
    return results


class StableCalibrationTests(unittest.TestCase):
    def test_all_roles_filters_and_modes(self):
        names = {'GK': 'Mike Maignan', 'DF': 'Virgil van Dijk',
                 'MF': 'Kevin De Bruyne', 'FW': 'Harry Kane'}
        for role, profile in role_profiles.items():
            for mode in ('role_search', 'stylistic', 'replacement'):
                with self.subTest(role=role, mode=mode):
                    req = create_request(role)
                    req['age']['max'] = None
                    req['search_mode'] = mode
                    if mode != 'role_search':
                        req['player_reference'] = names[profile['position']]
                    req['trait_adjustments'] = {'passing_quality': .8, 'distribution': .5}
                    broad = ranked(req)
                    req['explicit_role'] = True
                    full = ranked(req)
                    pd.testing.assert_frame_equal(full, broad.loc[full.index],
                                                  check_exact=False, rtol=0, atol=1e-12)
                    for filters in [dict(age={'min': None, 'max': 24}),
                                    dict(statistical_filters={'min_minutes': 1600})]:
                        narrowed = ranked({**req, **filters})
                        self.assertGreater(len(narrowed), 0)
                        self.assertLess(len(narrowed), len(full))
                        pd.testing.assert_frame_equal(narrowed, full.loc[narrowed.index],
                                                      check_exact=False, rtol=0, atol=1e-12)

    def test_de_bruyne_assist_threshold(self):
        req = create_request('creative_midfielder')
        req['age']['max'] = 27
        req.update(player_reference='Kevin De Bruyne', search_mode='stylistic')
        full = ranked(req)
        filtered = ranked({**req, 'statistical_filters': {'min_assists': 8}})
        self.assertEqual(len(filtered), 18)
        pd.testing.assert_frame_equal(filtered, full.loc[filtered.index],
                                      check_exact=False, rtol=0, atol=1e-12)

    def test_reweighting_after_cache_hit(self):
        req = create_request('creative_midfielder')
        req['trait_adjustments'] = {'passing_quality': 1}
        first = ranked(req)
        req['priorities'] = {'defending': 1}
        req['trait_adjustments'] = {'finishing': 1}
        changed = ranked(req).loc[first.index]
        self.assertFalse(first.role_fit.equals(changed.role_fit))
        self.assertFalse(first.trait_fit.equals(changed.trait_fit))

    def test_external_baseline_and_single_survivor(self):
        req = create_request('striker')
        req['trait_adjustments'] = {'finishing': 1}
        full = ranked(req)
        idx = full.index[15]
        single = ranked(req, df_data=scout.df.loc[[idx]].reset_index(drop=True), baseline_df=scout.df)
        self.assertEqual(len(single), 1)
        for col in ['role_fit', 'trait_fit', 'scout_score']:
            self.assertAlmostEqual(single.iloc[0][col], full.loc[idx, col])

    def test_raw_style_survives_compatibility(self):
        req = create_request('striker')
        req['player_reference'] = 'Harry Kane'
        style = ranked({**req, 'search_mode': 'stylistic'})
        replacement = ranked({**req, 'search_mode': 'replacement'}).loc[style.index]
        np.testing.assert_allclose(style.reference_similarity, replacement.reference_similarity)
        np.testing.assert_allclose(style.reference_cosine, replacement.reference_cosine)
        np.testing.assert_allclose(style.suitability_score, replacement.suitability_score)

    def test_versatility_and_unknowns(self):
        def striker(best, club, mode='role_search'):
            return compatibility('striker', mode, 'FW', best, club)[:2]
        self.assertEqual(striker('RW', 'LS'), ('direct', 1))
        self.assertEqual(striker('CF', 'RW'), ('compatible', .97))
        self.assertEqual(striker('RW', 'SUB'), ('mismatch', .82))
        self.assertEqual(striker('RW', 'RM', 'stylistic'), ('style_only', 1))
        self.assertEqual(striker('GK', 'RES'), ('conflict', 1))
        self.assertEqual(striker('CB', 'ST'), ('conflict', 1))
        self.assertEqual(striker(np.nan, 'SUB'), ('unknown', 1))
        self.assertEqual(striker(None, 'RES'), ('unknown', 1))

    def test_young_strikers_keep_eligibility(self):
        req = create_request('striker')
        req['age']['max'] = 23
        result = ranked(req)
        self.assertTrue((result.age <= 23).all())
        self.assertIn('Lamine Yamal', result.player.values)
        def count(frame):
            return sum(position_evidence('striker', 'role_search', scout.df.loc[idx])['tier']
                       in {'direct', 'compatible'} for idx in frame.index)
        self.assertGreaterEqual(count(result.head(10)), 6)
        self.assertGreater(count(result.head(10)), count(result.nlargest(10, 'role_fit')))

    def test_wide_pool_is_selective(self):
        rows = pd.DataFrame({
            'pos': ['MF', 'MF', 'MF', 'MF', 'MF', 'FW', 'DF', 'MF'],
            'fifa_best_position': ['RM', 'CM', 'CM', None, 'GK', None, 'LM', 'LW'],
            'fifa_club_position': ['SUB', 'RW', 'CAM', None, 'LM', None, 'LM', 'LM'],
        })
        self.assertEqual(list(scout.position_pool(rows, 'FW', True).index), [0, 1, 5, 7])
        self.assertEqual(list(scout.position_pool(rows, 'FW').index), [5])
        self.assertEqual(list(scout.position_pool(rows[['pos']], 'FW', True).index), [5])

    def test_foot_filter_preserves_scores_and_excludes_unknowns(self):
        for role in role_profiles:
            req = create_request(role)
            req['age']['max'] = None
            req['trait_adjustments'] = {'passing_quality': .8}
            full = ranked(req)
            for foot in ('Left', 'Right'):
                with self.subTest(role=role, foot=foot):
                    narrowed = ranked({**req, 'preferred_foot': foot})
                    expected = full.loc[scout.df.loc[full.index, 'fifa_foot'].eq(foot)]
                    self.assertGreater(len(expected), 0)
                    self.assertTrue(narrowed.scout_score.is_monotonic_decreasing)
                    pd.testing.assert_frame_equal(narrowed.sort_index(), expected.sort_index(), check_exact=False,
                                                  rtol=0, atol=1e-12)
