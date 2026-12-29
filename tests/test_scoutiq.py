import contextlib
import io
import sys
import unittest
from pathlib import Path
import pandas as pd
import numpy as np

# Ensure backend directory is in python path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from parser import ScoutRequest, PriorityAdjustments, TraitAdjustments, StatisticalFilters, ALLOWED_ROLES
from request import create_request, apply_age_modifier, apply_parser_output, role_profiles
from features import df as features_df, position_features, safe_ratio, PROXY_FEATURE_NOTES
from similarity import (
    ROLE_CONFIGS,
    SEARCH_MODE_WEIGHTS,
    Z_SCORE_CLIP,
    apply_sqrt_feature_weights,
    winsorize_zscores,
)
from scout import (
    scout_players,
    calculate_reference_similarity,
    calculate_role_quality_score,
    calculate_role_suitability_score,
    resolve_reference_player,
    resolve_search_mode,
    fit_position_baseline,
    _blend_components,
    ReferencePlayerNotFoundError,
    AmbiguousReferencePlayerError,
    feature_groups,
    trait_feature_groups,
    df as scout_df,
    all_seasons_df,
    latest_season,
)


class TestParserSchema(unittest.TestCase):
    """Test Pydantic schemas, defaults, and goalkeeper traits."""

    def test_priority_adjustments_defaults(self):
        pa = PriorityAdjustments()
        for field in [
            "goalkeeping", "defending", "passing", "progression",
            "possession", "creation", "attacking", "physical", "discipline"
        ]:
            self.assertEqual(getattr(pa, field), 0.0)

    def test_trait_adjustments_goalkeeper_traits_and_defaults(self):
        ta = TraitAdjustments()
        all_expected_traits = [
            "finishing", "aerial_dominance", "physical_strength",
            "hold_up_play", "ball_progression", "chance_creation",
            "press_resistance", "defensive_duels", "passing_quality",
            "ball_carrying", "shot_stopping",
            "distribution", "sweeping", "cross_claiming"
        ]
        for trait in all_expected_traits:
            self.assertTrue(hasattr(ta, trait), f"Missing trait: {trait}")
            self.assertEqual(getattr(ta, trait), 0.0)

    def test_scout_request_instantiation(self):
        sr = ScoutRequest(role="goalkeeper")
        self.assertEqual(sr.role, "goalkeeper")
        self.assertEqual(sr.age_preference, "any")
        self.assertIsNone(sr.min_age)
        self.assertIsNone(sr.max_age)
        self.assertEqual(sr.priority_adjustments.defending, 0.0)
        self.assertEqual(sr.trait_adjustments.cross_claiming, 0.0)
        self.assertIsNone(sr.statistical_filters.min_assists)
        self.assertIsNone(sr.statistical_filters.max_goals)

    def test_statistical_filters_defaults(self):
        sf = StatisticalFilters()
        for field in [
            "min_goals", "max_goals", "min_assists", "max_assists",
            "min_minutes", "max_minutes", "min_key_passes_p90", "max_key_passes_p90",
            "min_xa_p90", "max_xa_p90", "min_goals_p90", "max_goals_p90",
            "min_successful_dribbles_p90", "max_successful_dribbles_p90",
            "min_tackles_p90", "max_tackles_p90", "min_interceptions_p90", "max_interceptions_p90",
            "min_aerial_duels_won_p90", "max_aerial_duels_won_p90"
        ]:
            self.assertTrue(hasattr(sf, field), f"Missing filter field: {field}")
            self.assertIsNone(getattr(sf, field))

    def test_scout_request_allowed_roles(self):
        for role in ALLOWED_ROLES:
            sr = ScoutRequest(role=role)
            self.assertEqual(sr.role, role)


class TestRequestProcessing(unittest.TestCase):
    """Test request creation, age preference logic, and priority adjustments."""

    def test_create_base_request(self):
        req = create_request("creative_midfielder")
        self.assertEqual(req["role"], "creative_midfielder")
        self.assertEqual(req["position"], "MF")
        self.assertEqual(req["age"]["max"], 27)
        self.assertIn("creation", req["priorities"])

    def test_apply_age_modifier(self):
        req = create_request("striker")
        
        apply_age_modifier(req, "young")
        self.assertEqual(req["age"]["max"], 25)
        self.assertIsNone(req["age"]["min"])

        apply_age_modifier(req, "prime")
        self.assertEqual(req["age"]["min"], 25)
        self.assertEqual(req["age"]["max"], 29)

        apply_age_modifier(req, "experienced")
        self.assertEqual(req["age"]["min"], 27)
        self.assertIsNone(req["age"]["max"])

    def test_apply_parser_output_with_age_preference(self):
        req = create_request("striker")
        sr = ScoutRequest(role="striker", age_preference="young")
        updated = apply_parser_output(req, sr)
        self.assertEqual(updated["age"]["max"], 25)
        self.assertIsNone(updated["age"]["min"])

    def test_apply_parser_output_explicit_age_overrides_preference(self):
        req = create_request("striker")
        sr = ScoutRequest(role="striker", age_preference="young", max_age=21, min_age=18)
        updated = apply_parser_output(req, sr)
        self.assertEqual(updated["age"]["max"], 21)
        self.assertEqual(updated["age"]["min"], 18)

    def test_apply_parser_output_statistical_filters(self):
        req = create_request("creative_midfielder")
        sr = ScoutRequest(
            role="creative_midfielder",
            statistical_filters=StatisticalFilters(min_assists=8, max_goals=10)
        )
        updated = apply_parser_output(req, sr)
        self.assertIn("statistical_filters", updated)
        self.assertEqual(updated["statistical_filters"]["min_assists"], 8.0)
        self.assertEqual(updated["statistical_filters"]["max_goals"], 10.0)
        self.assertNotIn("min_goals", updated["statistical_filters"])


class TestFeaturePipeline(unittest.TestCase):
    """Test feature engineering, path resolution, and column uniqueness."""

    def test_dataframe_loaded_and_unique_columns(self):
        self.assertGreater(len(features_df), 1000)
        self.assertTrue(features_df.columns.is_unique)

    def test_required_features_exist_in_dataset(self):
        # Physical features
        self.assertIn("ss_topSpeed", features_df.columns)
        self.assertIn("distance_p90", features_df.columns)
        self.assertIn("sprints_p90", features_df.columns)

        # Goalkeeper features
        self.assertIn("high_claims_p90", features_df.columns)
        self.assertIn("punches_p90", features_df.columns)
        self.assertIn("saves_p90", features_df.columns)


class TestScoutingEngine(unittest.TestCase):
    """Test candidate scoring, adaptive trait blending, and weighted cosine similarity."""

    def test_pure_role_scoring_no_trait_dilution(self):
        req = create_request("defensive_midfielder")
        with contextlib.redirect_stdout(io.StringIO()):
            results = scout_players(req, number_of_players=5)
        self.assertFalse(results.empty)
        # Top candidate in pure role query should have maximum score 1.0 (100% percentile)
        top_score = results["scout_score"].iloc[0]
        self.assertAlmostEqual(top_score, 1.0, places=4)

    def test_trait_scoring_has_zero_effect_when_all_traits_zero(self):
        req_clean = create_request("winger")
        res_clean = scout_players(req_clean, number_of_players=5)

        # Same request with all zero traits explicitly provided
        req_zero_traits = create_request("winger")
        req_zero_traits["trait_adjustments"] = {
            t: 0.0 for t in trait_feature_groups.keys()
        }
        res_zero = scout_players(req_zero_traits, number_of_players=5)

        # Player order and scores must be identical
        pd.testing.assert_series_equal(
            res_clean["scout_score"].reset_index(drop=True),
            res_zero["scout_score"].reset_index(drop=True),
            check_exact=False,
            rtol=1e-5
        )
        self.assertEqual(
            res_clean["player"].tolist(),
            res_zero["player"].tolist()
        )

    def test_trait_scoring_shifts_ranking_when_active(self):
        req_normal = create_request("striker")
        res_normal = scout_players(req_normal, number_of_players=10)

        req_traits = create_request("striker")
        req_traits["trait_adjustments"] = {
            "finishing": 1.0,
            "aerial_dominance": 1.0,
        }
        res_traits = scout_players(req_traits, number_of_players=10)

        # Trait fit should activate and blend into final scores
        self.assertIn("scout_score", res_traits.columns)
        self.assertFalse(res_traits.empty)

    def test_goalkeeper_traits_including_cross_claiming(self):
        req_gk = create_request("goalkeeper")
        req_gk["trait_adjustments"] = {
            "shot_stopping": 0.8,
            "cross_claiming": 0.8,
            "distribution": 0.5,
            "sweeping": 0.5,
        }
        res_gk = scout_players(req_gk, number_of_players=5)
        self.assertFalse(res_gk.empty)
        self.assertTrue((res_gk["pos"] == "GK").all())

    def test_weighted_cosine_similarity_multiple_reference_players(self):
        test_cases = [
            ("Rodri", "defensive_midfielder", "MF"),
            ("Erling Haaland", "striker", "FW"),
            ("Virgil van Dijk", "centre_back", "DF"),
            ("Alisson", "goalkeeper", "GK"),
        ]

        for player_name, role, pos in test_cases:
            req = create_request(role)
            req["player_reference"] = player_name
            results = scout_players(req, number_of_players=5)

            self.assertFalse(results.empty)
            self.assertIn("reference_similarity", results.columns)

            # Target player must be excluded from recommendations
            self.assertNotIn(
                player_name.lower().strip(),
                results["player"].str.lower().str.strip().tolist()
            )

            # Similarity scores must be bounded in [0.0, 1.0]
            sims = results["reference_similarity"]
            self.assertTrue((sims >= 0.0).all())
            self.assertTrue((sims <= 1.0).all())

            # Display on 0-100 scale
            display_sims = sims * 100
            self.assertTrue((display_sims >= 0.0).all())
            self.assertTrue((display_sims <= 100.0).all())


class TestStatisticalFilters(unittest.TestCase):
    """Test hard statistical filters before scoring and ranking."""

    def test_filter_minimum_assists(self):
        req = create_request("creative_midfielder")
        req["statistical_filters"] = {"min_assists": 8}
        results = scout_players(req, number_of_players=10)

        self.assertFalse(results.empty)
        merged = results.merge(scout_df[["player", "ss_assists"]], on="player")
        self.assertTrue((merged["ss_assists"] >= 8).all())

        # Players with < 8 assists must be excluded
        self.assertNotIn("Rodrygo", results["player"].values)
        self.assertNotIn("Jeremy Doku", results["player"].values)
        self.assertNotIn("Chris Führich", results["player"].values)

    def test_filter_maximum_goals(self):
        req = create_request("striker")
        req["statistical_filters"] = {"max_goals": 10}
        results = scout_players(req, number_of_players=10)

        self.assertFalse(results.empty)
        merged = results.merge(scout_df[["player", "ss_goals"]], on="player")
        self.assertTrue((merged["ss_goals"] <= 10).all())

        # Top goalscorers exceeding 10 goals must be excluded
        self.assertNotIn("Kylian Mbappé", results["player"].values)
        self.assertNotIn("Erling Haaland", results["player"].values)

    def test_filter_minimum_minutes(self):
        req = create_request("defensive_midfielder")
        req["statistical_filters"] = {"min_minutes": 1500}
        results = scout_players(req, number_of_players=10)

        self.assertFalse(results.empty)
        merged = results.merge(scout_df[["player", "minutes"]], on="player")
        self.assertTrue((merged["minutes"] >= 1500).all())

    def test_filter_per90_thresholds(self):
        req = create_request("creative_midfielder")
        req["statistical_filters"] = {"min_key_passes_p90": 2.0}
        results = scout_players(req, number_of_players=10)

        self.assertFalse(results.empty)
        merged = results.merge(scout_df[["player", "key_passes_p90"]], on="player")
        self.assertTrue((merged["key_passes_p90"] >= 2.0).all())

    def test_multiple_simultaneous_filters(self):
        req = create_request("creative_midfielder")
        req["statistical_filters"] = {
            "min_assists": 5,
            "max_goals": 10,
            "min_minutes": 1200,
            "min_key_passes_p90": 1.5,
        }
        results = scout_players(req, number_of_players=10)

        self.assertFalse(results.empty)
        merged = results.merge(
            scout_df[["player", "ss_assists", "ss_goals", "minutes", "key_passes_p90"]],
            on="player"
        )
        self.assertTrue((merged["ss_assists"] >= 5).all())
        self.assertTrue((merged["ss_goals"] <= 10).all())
        self.assertTrue((merged["minutes"] >= 1200).all())
        self.assertTrue((merged["key_passes_p90"] >= 1.5).all())

    def test_missing_statistical_values(self):
        test_candidates = scout_df[scout_df["pos"].str.contains("MF")].head(25).copy()
        player_nan = test_candidates.iloc[0]["player"]
        test_candidates.iloc[0, test_candidates.columns.get_loc("ss_assists")] = np.nan

        req = create_request("creative_midfielder")
        req["statistical_filters"] = {"min_assists": 5}
        results = scout_players(req, number_of_players=5, df_data=test_candidates)

        # Player with missing assist data must not be returned
        self.assertNotIn(player_nan, results["player"].tolist())

    def test_latest_season_consistency(self):
        base_candidates = scout_df[scout_df["pos"].str.contains("MF")].head(20).copy()
        test_player = base_candidates.iloc[0]["player"]
        older_row = base_candidates.iloc[0:1].copy()
        older_row["season"] = 2425
        older_row["ss_assists"] = 15.0

        # Latest season record has only 2 assists
        base_candidates.iloc[0, base_candidates.columns.get_loc("season")] = 2526
        base_candidates.iloc[0, base_candidates.columns.get_loc("ss_assists")] = 2.0

        combined_df = pd.concat([base_candidates, older_row], ignore_index=True)

        req = create_request("creative_midfielder")
        req["statistical_filters"] = {"min_assists": 8}
        results = scout_players(req, number_of_players=10, df_data=combined_df)

        # Player must be evaluated on latest season (2 assists) and thus excluded
        self.assertNotIn(test_player, results["player"].tolist())

    def test_no_filters_requested_preserves_behaviour(self):
        req_plain = create_request("defensive_midfielder")
        res_plain = scout_players(req_plain, number_of_players=10)

        req_empty = create_request("defensive_midfielder")
        req_empty["statistical_filters"] = {}
        res_empty = scout_players(req_empty, number_of_players=10)

        self.assertEqual(res_plain["player"].tolist(), res_empty["player"].tolist())
        pd.testing.assert_series_equal(
            res_plain["scout_score"].reset_index(drop=True),
            res_empty["scout_score"].reset_index(drop=True)
        )

    def test_kevin_de_bruyne_creative_midfielder_with_8_assists(self):
        req = create_request("creative_midfielder")
        req["player_reference"] = "Kevin De Bruyne"
        req["statistical_filters"] = {"min_assists": 8}

        results = scout_players(req, number_of_players=10)
        self.assertFalse(results.empty)
        self.assertNotIn("Kevin De Bruyne", results["player"].values)
        self.assertIn("reference_similarity", results.columns)

        merged = results.merge(scout_df[["player", "ss_assists"]], on="player")
        self.assertTrue((merged["ss_assists"] >= 8).all())


class TestPhase2ASimilarity(unittest.TestCase):
    """Regression tests for Phase 2A stable baseline, historical lookup, error handling, and angular conversion."""

    def _pick_reference(self, pos, min_age=None):
        pool = scout_df[scout_df["pos"].str.contains(pos, na=False)].copy()
        pool = pool.sort_values("minutes", ascending=False).drop_duplicates("player", keep="first")
        if min_age is not None:
            aged = pool[pool["age"] >= min_age]
            if not aged.empty:
                pool = aged
        # Skip any player whose name is ambiguous across the dataset
        for _, row in pool.iterrows():
            try:
                resolve_reference_player(row["player"], all_seasons_df)
                return row["player"]
            except AmbiguousReferencePlayerError:
                continue
        self.fail(f"Could not find an unambiguous reference player for {pos}")

    def test_similarity_filter_invariance_all_positions(self):
        """Similarity between the same two players must be invariant to candidate filters across all positions."""
        filter_cases = [
            ("GK", "goalkeeper", {"min_minutes": 1800}),
            ("DF", "centre_back", {"min_tackles_p90": 1.5}),
            ("MF", "creative_midfielder", {"min_assists": 5}),
            ("FW", "striker", {"max_goals": 10}),
        ]

        for pos, role, stat_filters in filter_cases:
            ref_name = self._pick_reference(pos)
            full_pool = (
                scout_df[scout_df["pos"].str.contains(pos, na=False)]
                .sort_values("minutes", ascending=False)
                .drop_duplicates("player", keep="first")
            )
            unfiltered_sims, unfiltered_cos = calculate_reference_similarity(
                full_pool,
                ref_name,
                pos,
                reference_df=all_seasons_df,
                baseline_df=scout_df,
                return_raw_cosine=True,
                role=role,
            )

            # Restrict via both age limit and hard statistical filter
            req = create_request(role)
            req["player_reference"] = ref_name
            req["age"]["max"] = 27
            req["statistical_filters"] = stat_filters

            with contextlib.redirect_stdout(io.StringIO()):
                filtered_results = scout_players(req, number_of_players=50)
            self.assertFalse(filtered_results.empty, f"No results for {role} / {ref_name}")

            # Verify every returned player has identical similarity & cosine to unfiltered pool
            by_player = pd.DataFrame({
                "player": full_pool["player"].values,
                "sim": unfiltered_sims.values,
                "cos": unfiltered_cos.values,
            }).set_index("player")

            for _, row in filtered_results.iterrows():
                p = row["player"]
                self.assertAlmostEqual(
                    row["reference_similarity"],
                    by_player.loc[p, "sim"],
                    places=12,
                    msg=f"Similarity changed under filters for {pos}: {ref_name} vs {p}",
                )
                self.assertAlmostEqual(
                    row["reference_cosine"],
                    by_player.loc[p, "cos"],
                    places=12,
                    msg=f"Cosine changed under filters for {pos}: {ref_name} vs {p}",
                )

    def test_similarity_invariance_with_and_without_reference_in_pool(self):
        """Whether the reference player passes age/stat filters must not change other players' similarities."""
        for pos, role in [("GK", "goalkeeper"), ("DF", "centre_back"), ("MF", "defensive_midfielder"), ("FW", "striker")]:
            ref_name = self._pick_reference(pos)
            req_open = create_request(role)
            req_open["age"]["min"] = None
            req_open["age"]["max"] = None
            req_open["player_reference"] = ref_name
            with contextlib.redirect_stdout(io.StringIO()):
                res_open = scout_players(req_open, number_of_players=200)

            ref_age = scout_df.loc[scout_df["player"] == ref_name, "age"].iloc[0]
            req_excl = create_request(role)
            req_excl["age"]["min"] = None
            req_excl["age"]["max"] = int(ref_age) - 1
            req_excl["player_reference"] = ref_name
            with contextlib.redirect_stdout(io.StringIO()):
                res_excl = scout_players(req_excl, number_of_players=200)

            self.assertFalse(res_excl.empty)
            merged = res_excl.merge(
                res_open[["player", "reference_similarity", "reference_cosine"]],
                on="player",
                suffixes=("_excl", "_open"),
            )
            self.assertFalse(merged.empty)
            np.testing.assert_allclose(
                merged["reference_similarity_excl"].values,
                merged["reference_similarity_open"].values,
                rtol=0,
                atol=1e-12,
            )
            np.testing.assert_allclose(
                merged["reference_cosine_excl"].values,
                merged["reference_cosine_open"].values,
                rtol=0,
                atol=1e-12,
            )

    def test_historical_reference_lookup_all_positions(self):
        """Players present only in an earlier season resolve for similarity while candidates stay in latest season."""
        latest_players = set(scout_df["player"])
        role_by_pos = {
            "GK": "goalkeeper",
            "DF": "centre_back",
            "MF": "creative_midfielder",
            "FW": "striker",
        }

        for pos, role in role_by_pos.items():
            hist_pool = all_seasons_df[
                (all_seasons_df["season"] < latest_season)
                & (~all_seasons_df["player"].isin(latest_players))
                & (all_seasons_df["pos"].str.contains(pos, na=False))
            ]
            self.assertFalse(hist_pool.empty, f"Expected historical-only player for {pos}")

            ref_name = None
            ref_season = None
            for _, row in hist_pool.sort_values("minutes", ascending=False).iterrows():
                try:
                    resolved = resolve_reference_player(row["player"], all_seasons_df)
                    ref_name = resolved["player"]
                    ref_season = int(resolved["season"])
                    break
                except AmbiguousReferencePlayerError:
                    continue

            self.assertIsNotNone(ref_name)
            self.assertLess(ref_season, latest_season)

            req = create_request(role)
            req["player_reference"] = ref_name
            with contextlib.redirect_stdout(io.StringIO()):
                results = scout_players(req, number_of_players=1000)

            self.assertFalse(results.empty)
            self.assertTrue((results["reference_season"] == ref_season).all())
            # Candidates must still come strictly from the global latest season
            self.assertTrue(results["player"].isin(latest_players).all())
            # Similarity scores must be differentiated and include positive cosine matches
            self.assertGreater(results["reference_similarity"].nunique(), 1)
            self.assertGreater(results["reference_similarity"].max(), 0.5)

    def test_missing_reference_player_raises_explicitly(self):
        """Missing reference players raise ReferencePlayerNotFoundError instead of returning zero similarity."""
        req = create_request("creative_midfielder")
        req["player_reference"] = "Definitely Nonexistent Player XYZ"

        with self.assertRaises(ReferencePlayerNotFoundError):
            scout_players(req, number_of_players=5)

        mf_pool = scout_df[scout_df["pos"].str.contains("MF", na=False)].head(10)
        with self.assertRaises(ReferencePlayerNotFoundError):
            calculate_reference_similarity(
                mf_pool,
                "Definitely Nonexistent Player XYZ",
                "MF",
                reference_df=all_seasons_df,
            )

    def test_ambiguous_reference_player_raises_explicitly(self):
        """Ambiguous player names raise AmbiguousReferencePlayerError while same-player transfers do not."""
        # Synthetic collision: two distinct players with same name and different ages
        base_rows = scout_df[scout_df["pos"].str.contains("DF", na=False)].head(20).copy()
        row_a = base_rows.iloc[0].copy()
        row_b = base_rows.iloc[1].copy()
        row_a["player"] = "Shared Name Test"
        row_b["player"] = "Shared Name Test"
        row_a["age"] = 22.0
        row_b["age"] = 34.0
        row_a["season"] = latest_season
        row_b["season"] = latest_season
        colliding_df = pd.concat([base_rows, pd.DataFrame([row_a, row_b])], ignore_index=True)

        req = create_request("centre_back")
        req["player_reference"] = "Shared Name Test"
        with self.assertRaises(AmbiguousReferencePlayerError):
            scout_players(req, number_of_players=5, df_data=colliding_df)

        # Synthetic mid-season transfer: identical age and season totals must resolve cleanly
        transfer_a = base_rows.iloc[0].copy()
        transfer_b = base_rows.iloc[0].copy()
        transfer_a["player"] = "Transferred Player Test"
        transfer_b["player"] = "Transferred Player Test"
        transfer_a["team"] = "Club A"
        transfer_b["team"] = "Club B"
        transfer_df = pd.concat([base_rows, pd.DataFrame([transfer_a, transfer_b])], ignore_index=True)
        resolved = resolve_reference_player("Transferred Player Test", transfer_df)
        self.assertEqual(resolved["player"], "Transferred Player Test")

        # Real dataset collision check: any same-season age_span > 1 name must raise
        age_spans = (
            all_seasons_df.groupby(["player", "season"])["age"]
            .agg(lambda s: s.max() - s.min())
        )
        colliding_names = age_spans[age_spans > 1].index.get_level_values("player").unique().tolist()
        for name in colliding_names:
            with self.assertRaises(AmbiguousReferencePlayerError):
                resolve_reference_player(name, all_seasons_df)

    def test_angular_conversion_preserves_negative_cosines(self):
        """Negative cosine similarities map monotonically into (0.0, 0.5) rather than collapsing to 0.0."""
        for pos, role in [("GK", "goalkeeper"), ("DF", "centre_back"), ("MF", "defensive_midfielder"), ("FW", "striker")]:
            ref_name = self._pick_reference(pos)
            req = create_request(role)
            req["age"]["max"] = None
            req["player_reference"] = ref_name

            with contextlib.redirect_stdout(io.StringIO()):
                results = scout_players(req, number_of_players=1000)
            cos = results["reference_cosine"]
            sim = results["reference_similarity"]

            # Bounded ranges
            self.assertTrue(((cos >= -1.0) & (cos <= 1.0)).all())
            self.assertTrue(((sim >= 0.0) & (sim <= 1.0)).all())

            # Negative cosines must remain distinguishable and strictly between 0 and 0.5
            neg_mask = cos < 0
            self.assertTrue(neg_mask.any(), f"Expected some negative cosines in {pos}")
            self.assertTrue(((sim[neg_mask] >= 0.0) & (sim[neg_mask] < 0.5)).all())
            self.assertGreater(sim[neg_mask].nunique(), 1)

            # Exact angular conversion formula check
            expected = 1.0 - (np.arccos(np.clip(cos.values, -1.0, 1.0)) / np.pi)
            np.testing.assert_allclose(sim.values, expected, rtol=0, atol=1e-12)

            # Positive cosines strictly above 0.5
            pos_mask = cos > 0
            self.assertTrue((sim[pos_mask] > 0.5).all())

    def test_reference_player_always_excluded_case_insensitive(self):
        """Reference player is excluded from candidate results regardless of casing or whitespace."""
        for pos, role in [("GK", "goalkeeper"), ("DF", "centre_back"), ("MF", "defensive_midfielder"), ("FW", "striker")]:
            ref_name = self._pick_reference(pos)
            req = create_request(role)
            req["age"]["min"] = None
            req["age"]["max"] = None
            req["player_reference"] = f"  {ref_name.upper()}  "

            with contextlib.redirect_stdout(io.StringIO()):
                results = scout_players(req, number_of_players=1000)
            returned_lower = results["player"].str.lower().str.strip().tolist()
            self.assertNotIn(ref_name.lower().strip(), returned_lower)

    def test_constant_feature_baseline_no_nan_or_inf(self):
        """Constant features in the baseline produce finite similarity scores without NaN or inf."""
        subset = scout_df[scout_df["pos"].str.contains("GK", na=False)].head(15).copy()
        subset["saves_caught_p90"] = 0.0
        subset["penalty_saves_p90"] = 0.0
        ref_name = subset.iloc[0]["player"]

        sims, cos = calculate_reference_similarity(
            subset.iloc[1:],
            ref_name,
            "GK",
            reference_df=subset,
            baseline_df=subset,
            return_raw_cosine=True,
        )
        self.assertTrue(np.isfinite(sims.values).all())
        self.assertTrue(np.isfinite(cos.values).all())
        self.assertIsNotNone(fit_position_baseline(subset, "GK", ["saves_caught_p90", "penalty_saves_p90"]))

    def test_similarity_not_masked_by_percentile_ties_in_goalkeeper(self):
        """With angular similarity used directly, low/negative-cosine GKs should not crowd out top matches."""
        req = create_request("goalkeeper")
        req["age"]["max"] = 30
        ref_name = self._pick_reference("GK", min_age=31)
        req["player_reference"] = ref_name

        with contextlib.redirect_stdout(io.StringIO()):
            results = scout_players(req, number_of_players=5)
        self.assertFalse(results.empty)
        self.assertTrue((results["reference_similarity"] > 0.0).all())
        self.assertTrue((results["reference_cosine"] > -1.0).all())


class TestPhase2BScoutingIntelligence(unittest.TestCase):
    """Regression tests for Phase 2B role configs, sqrt weighting, separation of concerns, and modes."""

    def test_sqrt_feature_weights_prevent_squaring(self):
        """Dot product contribution scales linearly with w_i (not w_i^2) when using sqrt weights."""
        z_a = np.array([[1.0, 1.0]])
        z_b = np.array([[1.0, -1.0]])
        weights = np.array([4.0, 1.0])

        wa = apply_sqrt_feature_weights(z_a, weights)
        wb = apply_sqrt_feature_weights(z_b, weights)
        # Linear dot product = 4*(1*1) + 1*(1*-1) = 3; squared norms = 5 and 5 -> cos = 0.6
        cos = float(np.dot(wa[0], wb[0]) / (np.linalg.norm(wa[0]) * np.linalg.norm(wb[0])))
        self.assertAlmostEqual(cos, 0.6, places=12)

    def test_all_roles_configured_disjoint_and_valid_columns(self):
        """All 10 roles exist in ROLE_CONFIGS with valid features and zero quality/suitability overlap."""
        self.assertEqual(set(ROLE_CONFIGS.keys()), set(ALLOWED_ROLES))
        for role, cfg in ROLE_CONFIGS.items():
            self.assertIn(cfg["position"], ("GK", "DF", "MF", "FW"))
            style_keys = set(cfg["style_features"].keys())
            qual_keys = set(cfg["quality_features"].keys())
            suit_keys = set(cfg["suitability_features"].keys())

            self.assertTrue(style_keys, f"{role} missing style_features")
            self.assertTrue(qual_keys, f"{role} missing quality_features")
            self.assertTrue(suit_keys, f"{role} missing suitability_features")

            # Prevent double-counting between quality and suitability
            overlap = qual_keys & suit_keys
            self.assertEqual(overlap, set(), f"{role} overlaps quality & suitability: {overlap}")

            for col in style_keys | qual_keys | suit_keys:
                self.assertIn(col, all_seasons_df.columns, f"{role} references missing column {col}")

    def test_no_known_redundant_pairs_in_style_features(self):
        """Known near-duplicate pairs (r > 0.99 or exact counts) must not both appear in style_features."""
        banned_pairs = [
            ("passes_p90", "accurate_passes_p90"),
            ("runs_out_p90", "successful_runs_out_p90"),
            ("tackles_p90", "tackles_won_p90"),
        ]
        for role, cfg in ROLE_CONFIGS.items():
            keys = set(cfg["style_features"].keys())
            for a, b in banned_pairs:
                self.assertFalse(a in keys and b in keys, f"{role} still contains redundant pair ({a}, {b})")
            # Ultra-sparse GK events must stay out of style similarity vectors
            self.assertNotIn("saves_caught_p90", keys)
            self.assertNotIn("penalty_saves_p90", keys)

    def test_safe_ratio_and_winsorization(self):
        """safe_ratio avoids inf/errors on zero denominators and winsorize_zscores caps outliers."""
        num = pd.Series([10.0, 5.0, np.nan, 3.0])
        den = pd.Series([2.0, 0.0, 4.0, -1.0])
        res = safe_ratio(num, den)
        self.assertAlmostEqual(res.iloc[0], 5.0)
        self.assertTrue(np.isnan(res.iloc[1]))
        self.assertTrue(np.isnan(res.iloc[2]))
        self.assertTrue(np.isnan(res.iloc[3]))

        clipped = winsorize_zscores(np.array([-10.0, -2.5, 0.0, 1.5, 8.2]))
        self.assertEqual(clipped.min(), -Z_SCORE_CLIP)
        self.assertEqual(clipped.max(), Z_SCORE_CLIP)
        self.assertAlmostEqual(clipped[1], -2.5)

    def test_goalkeeper_quality_separates_efficiency_from_volume(self):
        """GK quality scoring must not reward saves_p90 (shot volume faced)."""
        self.assertNotIn("saves_p90", ROLE_CONFIGS["goalkeeper"]["quality_features"])
        self.assertNotIn("saves_p90", feature_groups["goalkeeping"])

        gks = scout_df[scout_df["pos"].str.contains("GK", na=False)].head(20).copy()
        eff_gk = gks.iloc[0:1].copy()
        vol_gk = gks.iloc[1:2].copy()
        eff_gk["player"] = "Efficient GK Test"
        eff_gk["saves_p90"] = 1.8
        eff_gk["save_pct"] = 0.82
        eff_gk["inside_box_save_pct"] = 0.78
        eff_gk["goals_prevented_p90"] = 0.35

        vol_gk["player"] = "High Volume GK Test"
        vol_gk["saves_p90"] = 5.5
        vol_gk["save_pct"] = 0.60
        vol_gk["inside_box_save_pct"] = 0.55
        vol_gk["goals_prevented_p90"] = -0.25

        test_df = pd.concat([gks, eff_gk, vol_gk], ignore_index=True)
        scores = calculate_role_quality_score(
            pd.concat([eff_gk, vol_gk], ignore_index=True),
            "goalkeeper",
            "GK",
            baseline_df=test_df,
        )
        self.assertGreater(scores.iloc[0], scores.iloc[1])

    def test_soft_role_suitability_differentiates_defenders_without_excluding(self):
        """Within DF, fullback and centre_back suitability scores separate wide vs central profiles softly."""
        df_pool = scout_df[scout_df["pos"].str.contains("DF", na=False)].copy()
        df_pool = df_pool.sort_values("minutes", ascending=False).drop_duplicates("player", keep="first")

        fb_suit = calculate_role_suitability_score(df_pool, "fullback", "DF", baseline_df=scout_df)
        cb_suit = calculate_role_suitability_score(df_pool, "centre_back", "DF", baseline_df=scout_df)

        self.assertEqual(len(fb_suit), len(df_pool))
        self.assertTrue(((fb_suit >= 0.0) & (fb_suit <= 1.0)).all())
        self.assertTrue(((cb_suit >= 0.0) & (cb_suit <= 1.0)).all())

        # Wide crossing/dribbling profile must correlate positively with FB suitability and negatively vs CB
        corr_fb_cross = fb_suit.corr(df_pool["cross_share"])
        corr_cb_clear = cb_suit.corr(df_pool["clearances_p90"])
        self.assertGreater(corr_fb_cross, 0.3)
        self.assertGreater(corr_cb_clear, 0.3)

    def test_search_modes_and_weight_redistribution(self):
        """role_search, stylistic, and replacement modes resolve cleanly and redistribute missing components."""
        self.assertIn("role_search", SEARCH_MODE_WEIGHTS)
        self.assertIn("stylistic", SEARCH_MODE_WEIGHTS)
        self.assertIn("replacement", SEARCH_MODE_WEIGHTS)

        # Auto mode resolution
        req_plain = create_request("striker")
        self.assertEqual(resolve_search_mode(req_plain), "role_search")
        req_plain["player_reference"] = "Some Player"
        self.assertEqual(resolve_search_mode(req_plain), "replacement")
        req_plain["search_mode"] = "stylistic"
        self.assertEqual(resolve_search_mode(req_plain), "stylistic")

        # Stylistic/replacement without reference gracefully falls back to role_search
        req_noref = create_request("striker")
        req_noref["search_mode"] = "stylistic"
        self.assertEqual(resolve_search_mode(req_noref), "role_search")

        # Missing component redistribution never penalizes candidates
        idx = pd.Index([0, 1])
        comps = {
            "a": pd.Series([0.8, 0.4], index=idx),
            "b": None,
            "c": pd.Series([np.nan, np.nan], index=idx),
        }
        blended = _blend_components(comps, {"a": 0.5, "b": 0.3, "c": 0.2}, idx)
        pd.testing.assert_series_equal(blended, comps["a"], check_names=False)

    def test_all_roles_run_across_search_modes_and_keep_filter_invariance(self):
        """Every supported role produces finite scores across role_search, stylistic, and replacement."""
        for role, cfg in ROLE_CONFIGS.items():
            pos = cfg["position"]
            pool = scout_df[scout_df["pos"].str.contains(pos, na=False)].sort_values("minutes", ascending=False)
            ref_name = None
            for _, row in pool.iterrows():
                try:
                    resolve_reference_player(row["player"], all_seasons_df)
                    ref_name = row["player"]
                    break
                except AmbiguousReferencePlayerError:
                    continue
            self.assertIsNotNone(ref_name)

            for mode in ("role_search", "stylistic", "replacement"):
                req = create_request(role)
                req["search_mode"] = mode
                if mode != "role_search":
                    req["player_reference"] = ref_name
                with contextlib.redirect_stdout(io.StringIO()):
                    res = scout_players(req, number_of_players=5)
                self.assertFalse(res.empty, f"Empty result for {role} in {mode}")
                self.assertTrue((res["search_mode"] == mode).all())
                for col in ("scout_score", "role_fit", "quality_score", "suitability_score"):
                    self.assertIn(col, res.columns)
                    self.assertTrue(np.isfinite(res[col].values).all())
                    self.assertTrue(((res[col] >= 0.0) & (res[col] <= 1.0)).all())

            # Check quality_score and suitability_score filter invariance
            req_open = create_request(role)
            req_open["age"]["max"] = None
            req_filt = create_request(role)
            req_filt["age"]["max"] = 25
            with contextlib.redirect_stdout(io.StringIO()):
                r_open = scout_players(req_open, number_of_players=1000)
                r_filt = scout_players(req_filt, number_of_players=1000)
            merged = r_filt.merge(
                r_open[["player", "quality_score", "suitability_score"]],
                on="player",
                suffixes=("_f", "_o"),
            )
            self.assertFalse(merged.empty)
            np.testing.assert_allclose(merged["quality_score_f"], merged["quality_score_o"], atol=1e-12)
            np.testing.assert_allclose(merged["suitability_score_f"], merged["suitability_score_o"], atol=1e-12)

    def test_proxy_notes_documented(self):
        """Proxy metrics (especially press_resistance and ball_progression) are explicitly documented."""
        self.assertIn("press_resistance", PROXY_FEATURE_NOTES)
        self.assertIn("ball_progression", PROXY_FEATURE_NOTES)
        self.assertIn("shot_stopping", PROXY_FEATURE_NOTES)
        self.assertIn("suitability_score", PROXY_FEATURE_NOTES)


if __name__ == "__main__":
    unittest.main()
