import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity

from features import df, position_features, negative_features, PROXY_FEATURE_NOTES


# ============================================================
# CONSTANTS & CENTRALIZED SEARCH MODE WEIGHTS
# ============================================================

Z_SCORE_CLIP = 3.0

# Centralized ranking weights across scouting modes.
# Any inactive or missing component has its weight dynamically redistributed
# across active components so candidates are never penalized unfairly.
SEARCH_MODE_WEIGHTS = {
    "role_search": {
        "no_traits": {"role_fit": 1.00},
        "with_traits": {"role_fit": 0.70, "trait_fit": 0.30},
    },
    "stylistic": {
        "no_traits": {
            "style_sim": 0.55,
            "suitability_score": 0.15,
            "role_fit": 0.15,
            "quality_score": 0.15,
        },
        "with_traits": {
            "style_sim": 0.45,
            "suitability_score": 0.12,
            "role_fit": 0.15,
            "quality_score": 0.13,
            "trait_fit": 0.15,
        },
    },
    "replacement": {
        "no_traits": {
            "style_sim": 0.38,
            "suitability_score": 0.15,
            "role_fit": 0.25,
            "quality_score": 0.22,
        },
        "with_traits": {
            "style_sim": 0.30,
            "suitability_score": 0.13,
            "role_fit": 0.22,
            "quality_score": 0.20,
            "trait_fit": 0.15,
        },
    },
}


# ============================================================
# ROLE-SPECIFIC CONFIGURATIONS (ALL 10 SUPPORTED ROLES)
# ============================================================
# Each role separates:
#   - style_features: pruned, non-redundant features capturing HOW/WHERE a player plays.
#     Weights are applied linearly as sqrt(w) prior to cosine similarity.
#   - quality_features: execution efficiency & outcome quality (disjoint from suitability).
#   - suitability_features: soft signed role-shape archetype inside the broad position group
#     (positive = typical of role, negative = atypical of role; disjoint from quality).
#   - role_fit_exclude_in_blend: features already in quality_features so role_fit does not
#     double-count them when quality_score is active in stylistic/replacement modes.

ROLE_CONFIGS = {
    "goalkeeper": {
        "position": "GK",
        "style_features": {
            "saves_p90": 0.8,               # Shot volume faced (context/style, NOT quality)
            "parry_share": 0.9,
            "high_claims_p90": 1.1,
            "punches_p90": 0.9,
            "runs_out_p90": 1.2,
            "goal_kicks_p90": 1.0,
            "long_ball_share": 1.2,
            "accurate_long_balls_p90": 1.0,
            "touches_p90": 1.0,
        },
        "quality_features": {
            "goals_prevented_p90": 1.5,
            "save_pct": 1.4,
            "inside_box_save_pct": 1.3,
            "claim_success_pct": 1.0,
            "sweep_success_pct": 0.9,
            "ss_accurateLongBallsPercentage": 1.0,
            "error_lead_to_shot_p90": 0.8,
        },
        "suitability_features": {
            "goal_kicks_p90": 0.8,
            "runs_out_p90": 1.0,
            "high_claims_p90": 0.9,
            "long_ball_share": 0.6,
        },
    },
    "centre_back": {
        "position": "DF",
        "style_features": {
            "tackles_won_p90": 1.2,
            "interceptions_p90": 1.3,
            "clearances_p90": 1.4,
            "blocked_shots_p90": 1.0,
            "aerial_duels_won_p90": 1.3,
            "ground_duels_won_p90": 1.0,
            "own_half_pass_share": 1.1,
            "long_ball_share": 1.1,
            "cross_share": 0.9,
            "dribble_attempts_p90": 0.9,
        },
        "quality_features": {
            "ss_aerialDuelsWonPercentage": 1.3,
            "ss_groundDuelsWonPercentage": 1.2,
            "ss_tacklesWonPercentage": 1.1,
            "ss_accuratePassesPercentage": 1.0,
            "dribbled_past_p90": 1.0,
            "error_lead_to_shot_p90": 1.0,
        },
        "suitability_features": {
            "clearances_p90": 1.4,
            "aerial_duels_won_p90": 1.2,
            "blocked_shots_p90": 1.0,
            "own_half_pass_share": 0.9,
            "cross_share": -1.3,
            "dribble_attempts_p90": -0.9,
        },
    },
    "ball_playing_centre_back": {
        "position": "DF",
        "style_features": {
            "tackles_won_p90": 1.0,
            "interceptions_p90": 1.2,
            "clearances_p90": 1.2,
            "aerial_duels_won_p90": 1.1,
            "accurate_passes_p90": 1.3,
            "opp_half_pass_share": 1.2,
            "long_ball_share": 1.2,
            "accurate_chipped_passes_p90": 1.1,
            "xg_buildup_share": 1.2,
            "cross_share": 0.8,
        },
        "quality_features": {
            "ss_accuratePassesPercentage": 1.4,
            "ss_accurateLongBallsPercentage": 1.2,
            "ss_aerialDuelsWonPercentage": 1.1,
            "ss_groundDuelsWonPercentage": 1.1,
            "ss_tacklesWonPercentage": 1.0,
            "possession_lost_p90": 0.9,
            "error_lead_to_shot_p90": 1.0,
        },
        "suitability_features": {
            "clearances_p90": 1.2,
            "aerial_duels_won_p90": 1.0,
            "blocked_shots_p90": 0.8,
            "xg_buildup_share": 1.0,
            "accurate_passes_p90": 1.0,
            "cross_share": -1.3,
        },
    },
    "fullback": {
        "position": "DF",
        "style_features": {
            "tackles_won_p90": 1.1,
            "interceptions_p90": 0.9,
            "clearances_p90": 1.0,
            "ground_duels_won_p90": 1.0,
            "cross_share": 1.4,
            "accurate_crosses_p90": 1.2,
            "dribble_attempts_p90": 1.2,
            "final_third_pass_share": 1.2,
            "sprints_p90": 1.1,
            "key_passes_p90": 1.0,
        },
        "quality_features": {
            "ss_accurateCrossesPercentage": 1.1,
            "ss_groundDuelsWonPercentage": 1.2,
            "ss_tacklesWonPercentage": 1.0,
            "ss_successfulDribblesPercentage": 0.9,
            "ss_accuratePassesPercentage": 0.9,
            "dribbled_past_p90": 1.0,
        },
        "suitability_features": {
            "cross_share": 1.5,
            "accurate_crosses_p90": 1.2,
            "dribble_attempts_p90": 1.0,
            "sprints_p90": 1.0,
            "final_third_pass_share": 1.0,
            "clearances_p90": -1.1,
            "aerial_duels_won_p90": -0.9,
        },
    },
    "defensive_midfielder": {
        "position": "MF",
        "style_features": {
            "ball_recoveries_p90": 1.4,
            "tackles_won_p90": 1.3,
            "interceptions_p90": 1.3,
            "own_half_pass_share": 1.1,
            "opp_half_pass_share": 1.0,
            "long_ball_share": 1.1,
            "xg_buildup_share": 1.2,
            "accurate_passes_p90": 1.2,
            "dribble_attempts_p90": 0.8,
            "shots_p90": 0.9,
        },
        "quality_features": {
            "ss_accuratePassesPercentage": 1.4,
            "ss_groundDuelsWonPercentage": 1.3,
            "ss_tacklesWonPercentage": 1.1,
            "dispossessed_p90": 1.2,         # Proxy for press resistance
            "possession_lost_p90": 1.0,      # Proxy for press resistance
            "dribbled_past_p90": 0.9,
        },
        "suitability_features": {
            "ball_recoveries_p90": 1.3,
            "interceptions_p90": 1.2,
            "tackles_won_p90": 1.1,
            "own_half_pass_share": 1.0,
            "xg_buildup_share": 0.8,
            "shots_p90": -0.9,
            "inside_box_shot_share": -0.8,
        },
    },
    "box_to_box_midfielder": {
        "position": "MF",
        "style_features": {
            "ball_recoveries_p90": 1.2,
            "tackles_won_p90": 1.1,
            "interceptions_p90": 1.0,
            "opp_half_pass_share": 1.1,
            "final_third_pass_share": 1.1,
            "dribble_attempts_p90": 1.1,
            "xg_chain_p90": 1.2,
            "distance_p90": 1.2,
            "sprints_p90": 1.0,
            "shots_p90": 1.0,
        },
        "quality_features": {
            "ss_groundDuelsWonPercentage": 1.2,
            "ss_accuratePassesPercentage": 1.1,
            "ss_successfulDribblesPercentage": 0.9,
            "np_xg_p90": 0.9,
            "xa_p90": 0.9,
            "dispossessed_p90": 0.9,         # Proxy for press resistance
        },
        "suitability_features": {
            "distance_p90": 1.2,
            "sprints_p90": 1.0,
            "ball_recoveries_p90": 1.1,
            "xg_chain_p90": 1.0,
            "dribble_attempts_p90": 0.9,
            "tackles_won_p90": 0.8,
        },
    },
    "deep_lying_playmaker": {
        "position": "MF",
        "style_features": {
            "accurate_passes_p90": 1.4, "own_half_pass_share": 1.3,
            "accurate_long_balls_p90": 1.2, "xg_buildup_share": 1.2,
            "accurate_final_third_passes_p90": 1.0, "key_passes_p90": .8,
            "ball_recoveries_p90": .9, "interceptions_p90": .7,
        },
        "quality_features": {
            "ss_accuratePassesPercentage": 1.4, "ss_accurateLongBallsPercentage": 1.1,
            "possession_lost_p90": .8, "dispossessed_p90": .8, "xa_p90": .7,
        },
        "suitability_features": {
            "accurate_passes_p90": 1.4, "own_half_pass_share": 1.1,
            "accurate_long_balls_p90": 1.1, "xg_buildup_share": 1.2,
            "accurate_final_third_passes_p90": .9, "ball_recoveries_p90": .8,
            "shots_p90": -.6,
        },
    },
    "creative_midfielder": {
        "position": "MF",
        "style_features": {
            "key_passes_p90": 1.3,
            "accurate_chipped_passes_p90": 1.2,
            "final_third_pass_share": 1.3,   # Proxy for ball progression
            "opp_half_pass_share": 1.1,      # Proxy for ball progression
            "dribble_attempts_p90": 1.1,     # Proxy for ball progression / carrying
            "cross_share": 0.9,
            "xg_buildup_share": 1.0,
            "shots_p90": 0.9,
            "ball_recoveries_p90": 0.8,
        },
        "quality_features": {
            "xa_p90": 1.4,
            "big_chances_created_p90": 1.3,
            "ss_accuratePassesPercentage": 1.0,
            "ss_successfulDribblesPercentage": 1.0,
            "dispossessed_p90": 0.8,         # Proxy for press resistance
        },
        "suitability_features": {
            "final_third_pass_share": 1.3,
            "opp_half_pass_share": 1.1,
            "accurate_chipped_passes_p90": 1.1,
            "dribble_attempts_p90": 1.0,
            "key_passes_p90": 1.1,
            "clearances_p90": -0.9,
            "own_half_pass_share": -0.9,
        },
    },
    "winger": {
        "position": "FW",
        "style_features": {
            "dribble_attempts_p90": 1.4,
            "cross_share": 1.3,
            "accurate_crosses_p90": 1.2,
            "final_third_pass_share": 1.1,
            "key_passes_p90": 1.1,
            "inside_box_shot_share": 1.0,
            "sprints_p90": 1.1,
            "fouled_p90": 0.9,
            "touches_p90": 0.9,
        },
        "quality_features": {
            "xa_p90": 1.3,
            "big_chances_created_p90": 1.2,
            "ss_successfulDribblesPercentage": 1.2,
            "ss_accurateCrossesPercentage": 1.1,
            "np_xg_p90": 0.9,
            "dispossessed_p90": 0.7,
        },
        "suitability_features": {
            "cross_share": 1.4,
            "dribble_attempts_p90": 1.3,
            "sprints_p90": 1.1,
            "final_third_pass_share": 1.0,
            "inside_box_shot_share": -0.9,
        },
    },
    "inside_forward": {
        "position": "FW",
        "style_features": {
            "inside_box_shot_share": 1.3,
            "shots_p90": 1.2,
            "dribble_attempts_p90": 1.2,
            "cross_share": 1.0,
            "key_passes_p90": 1.0,
            "xg_chain_p90": 1.1,
            "touches_p90": 0.9,
            "sprints_p90": 0.9,
        },
        "quality_features": {
            "np_xg_p90": 1.4,
            "goals_p90": 1.3,
            "np_g_minus_xg_p90": 0.8,
            "xa_p90": 1.0,
            "ss_successfulDribblesPercentage": 1.0,
            "shots_on_target_p90": 1.0,
        },
        "suitability_features": {
            "inside_box_shot_share": 1.3,
            "dribble_attempts_p90": 1.2,
            "shots_p90": 1.0,
            "cross_share": -1.1,
        },
    },
    "striker": {
        "position": "FW",
        "style_features": {
            "inside_box_shot_share": 1.4,
            "shots_p90": 1.2,
            "aerial_duels_won_p90": 1.2,
            "fouled_p90": 0.9,
            "cross_share": 1.0,
            "dribble_attempts_p90": 0.9,
            "key_passes_p90": 0.9,
            "touches_p90": 1.0,
            "xg_buildup_share": 1.0,
        },
        "quality_features": {
            "np_xg_p90": 1.5,
            "goals_p90": 1.4,
            "shots_on_target_p90": 1.2,
            "np_g_minus_xg_p90": 0.8,
            "ss_aerialDuelsWonPercentage": 0.9,
            "xa_p90": 0.7,
        },
        "suitability_features": {
            "inside_box_shot_share": 1.5,
            "aerial_duels_won_p90": 1.1,
            "shots_p90": 1.1,
            "fouled_p90": 0.7,
            "cross_share": -1.3,
            "final_third_pass_share": -1.0,
        },
    },
}


def winsorize_zscores(values, clip=Z_SCORE_CLIP):
    """Cap standardized z-scores to [-clip, +clip] to limit sparse-event outliers."""
    return np.clip(np.asarray(values, dtype=float), -clip, clip)


def apply_sqrt_feature_weights(z_values, weight_values):
    """
    Apply square-root weights so dot products inside cosine similarity weight
    each feature linearly by w_i rather than w_i^2.
    """
    safe_weights = np.maximum(np.asarray(weight_values, dtype=float), 0.0)
    return np.asarray(z_values, dtype=float) * np.sqrt(safe_weights)


# ============================================================
# USE LATEST SEASON
# ============================================================

latest_season = df["season"].max()

df = df[
    (df["season"] == latest_season) &
    (df["minutes"] >= 630)
].copy()


# ============================================================
# SCOUTING WEIGHTS
# ============================================================

weights = {
    "passes_p90": 1.3,
    "accurate_passes_p90": 1.2,
    "accurate_final_third_passes_p90": 1.3,
    "accurate_opposition_half_passes_p90": 1.3,
    "accurate_own_half_passes_p90": 1.1,
    "accurate_long_balls_p90": 1.1,

    "tackles_p90": 1.4,
    "tackles_won_p90": 1.4,
    "interceptions_p90": 1.4,

    "possession_won_p90": 1.2,
    "touches_p90": 1.1,
    "possession_lost_p90": 1.1,

    "key_passes_p90": 1.0,
    "successful_dribbles_p90": 1.0,

    "goals_p90": 0.7,
    "assists_p90": 0.7,
    "np_xg_p90": 0.6,
    "xa_p90": 0.7,
    "xg_chain_p90": 0.8,

    "dispossessed_p90": 1.0,

    "ss_accuratePassesPercentage": 1.2,
    "ss_successfulDribblesPercentage": 1.0,
    "ss_groundDuelsWonPercentage": 1.2,
}


# ============================================================
# FIND SIMILAR PLAYERS
# ============================================================

def find_similar_players(player_name, position, number_of_players=10):

    features = position_features[position]

    # --------------------------------------------------------
    # FIND TARGET PLAYER
    # --------------------------------------------------------

    target = df[
        (df["player"] == player_name) &
        (df["pos"].str.contains(position, na=False))
    ]

    if target.empty:
        print(f"Player not found: {player_name}")
        return

    target = target.iloc[0]

    # --------------------------------------------------------
    # FIND CANDIDATES
    # --------------------------------------------------------

    candidates = df[
        df["pos"].str.contains(position, na=False)
    ].copy()

    # One row per player
    candidates = candidates.drop_duplicates(
        subset="player"
    )

    # Remove players missing required statistics
    candidates = candidates.dropna(
        subset=features
    )

    # Make sure target has all required statistics
    if target[features].isna().any():
        print(f"{player_name} is missing required statistics.")
        return

    # --------------------------------------------------------
    # NORMALIZE
    # --------------------------------------------------------

    scaler = StandardScaler()

    combined = pd.concat(
        [
            pd.DataFrame(
                [target[features].values],
                columns=features
            ),
            candidates[features]
        ],
        ignore_index=True
    )

    normalized = winsorize_zscores(scaler.fit_transform(combined))

    # --------------------------------------------------------
    # APPLY SCOUTING WEIGHTS (linear via sqrt(w))
    # --------------------------------------------------------

    weight_values = [
        weights.get(feature, 1.0)
        for feature in features
    ]

    normalized = apply_sqrt_feature_weights(normalized, weight_values)

    # --------------------------------------------------------
    # COSINE SIMILARITY
    # --------------------------------------------------------

    target_normalized = normalized[0].reshape(1, -1)
    candidate_normalized = normalized[1:]

    similarities = cosine_similarity(
        target_normalized,
        candidate_normalized
    )[0]

    candidates["similarity"] = similarities

    # Don't recommend target player himself
    candidates = candidates[
        candidates["player"] != player_name
    ]

    # --------------------------------------------------------
    # RANK RESULTS
    # --------------------------------------------------------

    results = candidates.sort_values(
        "similarity",
        ascending=False
    ).head(number_of_players)

    print(f"\nSimilar players to {player_name}")
    print(f"Season: {latest_season}")
    print(f"Position: {position}")

    print(
        results[
            [
                "player",
                "team",
                "league",
                "pos",
                "age",
                "similarity"
            ]
        ].to_string(index=False)
    )


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":
    find_similar_players(
        "Rodri",
        "MF",
        10
    )