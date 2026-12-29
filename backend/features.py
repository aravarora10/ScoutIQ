from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler


def safe_ratio(numerator, denominator):
    """Divide numerator by denominator safely, returning NaN when denominator <= 0 or missing."""
    num = pd.to_numeric(numerator, errors="coerce")
    den = pd.to_numeric(denominator, errors="coerce")
    return pd.Series(
        np.where((den > 0) & num.notna() & den.notna(), num / den, np.nan),
        index=num.index,
        dtype=float,
    )


# ============================================================
# LOAD DATA
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "player_seasons.csv"

df = pd.read_csv(DATA_PATH).copy()

df["minutes"] = df["ss_minutesPlayed"]

# Minimum 630 minutes (~7 full matches)
df = df[df["minutes"] >= 630].copy()


# ============================================================
# PER-90 STATISTICS
# ============================================================

per90_stats = {
    "goals_p90": "ss_goals",
    "assists_p90": "ss_assists",
    "passes_p90": "ss_totalPasses",
    "accurate_passes_p90": "ss_accuratePasses",
    "key_passes_p90": "ss_keyPasses",
    "successful_dribbles_p90": "ss_successfulDribbles",
    "tackles_p90": "ss_tackles",
    "tackles_won_p90": "ss_tacklesWon",
    "interceptions_p90": "ss_interceptions",
    "clearances_p90": "ss_clearances",
    "blocked_shots_p90": "ss_blockedShots",
    "ground_duels_won_p90": "ss_groundDuelsWon",
    "aerial_duels_won_p90": "ss_aerialDuelsWon",
    "shots_p90": "ss_totalShots",
    "shots_on_target_p90": "ss_shotsOnTarget",
    "possession_lost_p90": "ss_possessionLost",
    "possession_won_p90": "ss_possessionWonAttThird",
    "touches_p90": "ss_touches",
    "dispossessed_p90": "ss_dispossessed",
    "accurate_long_balls_p90": "ss_accurateLongBalls",
    "accurate_final_third_passes_p90": "ss_accurateFinalThirdPasses",
    "accurate_opposition_half_passes_p90": "ss_accurateOppositionHalfPasses",
    "accurate_own_half_passes_p90": "ss_accurateOwnHalfPasses",
    "accurate_crosses_p90": "ss_accurateCrosses",
    "fouled_p90": "ss_wasFouled",
    "fouls_p90": "ss_fouls",

    # Goalkeeper stats
    "saves_p90": "ss_saves",
    "goals_prevented_p90": "ss_goalsPrevented",
    "goals_conceded_p90": "ss_goalsConceded",
    "saves_caught_p90": "ss_savesCaught",
    "saves_parried_p90": "ss_savesParried",
    "saved_shots_inside_p90": "ss_savedShotsFromInsideTheBox",
    "saved_shots_outside_p90": "ss_savedShotsFromOutsideTheBox",
    "penalty_saves_p90": "ss_penaltySave",
    "high_claims_p90": "ss_highClaims",
    "punches_p90": "ss_punches",
    "successful_runs_out_p90": "ss_successfulRunsOut",
    "runs_out_p90": "ss_runsOut",
    "goal_kicks_p90": "ss_goalKicks",

    "big_chances_created_p90": "ss_bigChancesCreated",
    "successful_dribbles_p90": "ss_successfulDribbles",
    "pass_to_assist_p90": "ss_passToAssist",

    "aerial_duels_won_p90": "ss_aerialDuelsWon",

    "ball_recoveries_p90": "ss_ballRecovery",

    "goals_inside_box_p90": "ss_goalsFromInsideTheBox",
    "goals_outside_box_p90": "ss_goalsFromOutsideTheBox",

    "shots_inside_box_p90": "ss_shotsFromInsideTheBox",
    "shots_outside_box_p90": "ss_shotsFromOutsideTheBox",

    "total_long_balls_p90": "ss_totalLongBalls",
    "total_crosses_p90": "ss_totalCross",

    "yellow_cards_p90": "ss_yellowCards",
    "red_cards_p90": "ss_redCards",

    "distance_p90": "ss_kilometersCovered",
    "sprints_p90": "ss_numberOfSprints",

    # Phase 2B additions (proxy-safe event rates)
    "accurate_chipped_passes_p90": "ss_accurateChippedPasses",
    "dribble_attempts_p90": "ss_totalContest",
    "error_lead_to_shot_p90": "ss_errorLeadToShot",
    "dribbled_past_p90": "ss_dribbledPast",
    "xg_buildup_p90": "us_xg_buildup",
}

new_cols = {
    new_name: safe_ratio(df[raw_name], df["minutes"]) * 90.0
    for new_name, raw_name in per90_stats.items()
    if raw_name in df.columns
}

# Derived style and efficiency ratios (all safe-divided)
derived_ratio_specs = {
    # Goalkeeper shot-stopping efficiency (separated from shot volume faced)
    "save_pct": (
        df["ss_saves"],
        df["ss_saves"] + df["ss_goalsConceded"],
    ) if {"ss_saves", "ss_goalsConceded"}.issubset(df.columns) else None,
    "inside_box_save_pct": (
        df["ss_savedShotsFromInsideTheBox"],
        df["ss_savedShotsFromInsideTheBox"] + df["ss_goalsConcededInsideTheBox"],
    ) if {"ss_savedShotsFromInsideTheBox", "ss_goalsConcededInsideTheBox"}.issubset(df.columns) else None,
    "claim_success_pct": (
        df["ss_highClaims"],
        df["ss_highClaims"] + df["ss_crossesNotClaimed"],
    ) if {"ss_highClaims", "ss_crossesNotClaimed"}.issubset(df.columns) else None,
    "sweep_success_pct": (
        df["ss_successfulRunsOut"],
        df["ss_runsOut"],
    ) if {"ss_successfulRunsOut", "ss_runsOut"}.issubset(df.columns) else None,
    "parry_share": (
        df["ss_savesParried"],
        df["ss_saves"],
    ) if {"ss_savesParried", "ss_saves"}.issubset(df.columns) else None,

    # Outfield passing/zone/shot style shares (reduce possession-volume confounding)
    "opp_half_pass_share": (
        df["ss_accurateOppositionHalfPasses"],
        df["ss_accuratePasses"],
    ) if {"ss_accurateOppositionHalfPasses", "ss_accuratePasses"}.issubset(df.columns) else None,
    "final_third_pass_share": (
        df["ss_accurateFinalThirdPasses"],
        df["ss_accuratePasses"],
    ) if {"ss_accurateFinalThirdPasses", "ss_accuratePasses"}.issubset(df.columns) else None,
    "own_half_pass_share": (
        df["ss_accurateOwnHalfPasses"],
        df["ss_accuratePasses"],
    ) if {"ss_accurateOwnHalfPasses", "ss_accuratePasses"}.issubset(df.columns) else None,
    "long_ball_share": (
        df["ss_totalLongBalls"],
        df["ss_totalPasses"],
    ) if {"ss_totalLongBalls", "ss_totalPasses"}.issubset(df.columns) else None,
    "cross_share": (
        df["ss_totalCross"],
        df["ss_totalPasses"],
    ) if {"ss_totalCross", "ss_totalPasses"}.issubset(df.columns) else None,
    "inside_box_shot_share": (
        df["ss_shotsFromInsideTheBox"],
        df["ss_totalShots"],
    ) if {"ss_shotsFromInsideTheBox", "ss_totalShots"}.issubset(df.columns) else None,
    "xg_buildup_share": (
        df["us_xg_buildup"],
        df["us_xg_chain"],
    ) if {"us_xg_buildup", "us_xg_chain"}.issubset(df.columns) else None,
}

for ratio_name, operands in derived_ratio_specs.items():
    if operands is not None:
        new_cols[ratio_name] = safe_ratio(operands[0], operands[1])

if "np_g_minus_xg" in df.columns:
    new_cols["np_g_minus_xg_p90"] = safe_ratio(df["np_g_minus_xg"], df["minutes"]) * 90.0

existing_to_drop = [col for col in new_cols if col in df.columns]
if existing_to_drop:
    df = df.drop(columns=existing_to_drop)

df = pd.concat([df, pd.DataFrame(new_cols, index=df.index)], axis=1)


# ============================================================
# POSITION-SPECIFIC FEATURES
# ============================================================

goalkeeper_features = [
    "saves_p90",
    "goals_prevented_p90",
    "goals_conceded_p90",
    "saves_caught_p90",
    "saves_parried_p90",
    "saved_shots_inside_p90",
    "saved_shots_outside_p90",
    "penalty_saves_p90",
    "high_claims_p90",
    "punches_p90",
    "successful_runs_out_p90",
    "runs_out_p90",
    "goal_kicks_p90",
    "accurate_long_balls_p90",
    "ss_accurateLongBallsPercentage",
]

defender_features = [
    "tackles_p90",
    "tackles_won_p90",
    "interceptions_p90",
    "clearances_p90",
    "blocked_shots_p90",
    "ground_duels_won_p90",
    "aerial_duels_won_p90",
    "accurate_passes_p90",
    "accurate_final_third_passes_p90",
    "accurate_opposition_half_passes_p90",
    "accurate_long_balls_p90",
    "successful_dribbles_p90",
    "touches_p90",
    "possession_lost_p90",
    "ss_groundDuelsWonPercentage",
    "ss_aerialDuelsWonPercentage",
    "ss_tacklesWonPercentage",
    "ss_accuratePassesPercentage",
    "ss_accurateLongBallsPercentage",
]

midfielder_features = [
    "passes_p90",
    "accurate_passes_p90",
    "accurate_final_third_passes_p90",
    "accurate_opposition_half_passes_p90",
    "accurate_own_half_passes_p90",
    "accurate_long_balls_p90",
    "key_passes_p90",
    "successful_dribbles_p90",
    "tackles_p90",
    "interceptions_p90",
    "possession_won_p90",
    "touches_p90",
    "possession_lost_p90",
    "dispossessed_p90",
    "goals_p90",
    "assists_p90",
    "np_xg_p90",
    "xa_p90",
    "xg_chain_p90",
    "ss_accuratePassesPercentage",
    "ss_successfulDribblesPercentage",
    "ss_groundDuelsWonPercentage",
]

forward_features = [
    "goals_p90",
    "assists_p90",
    "np_xg_p90",
    "xa_p90",
    "xg_chain_p90",
    "shots_p90",
    "shots_on_target_p90",
    "key_passes_p90",
    "successful_dribbles_p90",
    "touches_p90",
    "possession_lost_p90",
    "dispossessed_p90",
    "fouled_p90",
    "accurate_crosses_p90",
    "ss_successfulDribblesPercentage",
    "ss_accurateCrossesPercentage",
]

# ============================================================
# FEATURES WHERE LOWER IS BETTER
# ============================================================

negative_features = {
    "possession_lost_p90",
    "dispossessed_p90",
    "fouls_p90",
    "yellow_cards_p90",
    "red_cards_p90",
    "goals_conceded_p90",
    "error_lead_to_shot_p90",
    "dribbled_past_p90",
}

# Statistical proxy transparency: these concepts are approximated from event totals/shares,
# not directly measured with optical tracking or event-level pass/carry graphs.
PROXY_FEATURE_NOTES = {
    "press_resistance": (
        "Proxy based on dispossessed_p90, possession_lost_p90, ground_duels_won_p90, and "
        "pass accuracy; does not directly measure defensive pressure intensity or opponent proximity."
    ),
    "ball_progression": (
        "Proxy based on opp_half_pass_share, final_third_pass_share, accurate_chipped_passes_p90, "
        "and dribble_attempts_p90; does not directly measure progressive pass/carry distance."
    ),
    "shot_stopping": (
        "Efficiency-based (save_pct, inside_box_save_pct, goals_prevented_p90). "
        "saves_p90 reflects shot volume faced (team defensive context) and is excluded from quality."
    ),
    "suitability_score": (
        "Soft statistical archetype alignment within broad position tags (GK/DF/MF/FW); "
        "not a verified tactical position classification."
    ),
}


# ============================================================
# POSITION MAP
# ============================================================

position_features = {
    "GK": goalkeeper_features,
    "DF": defender_features,
    "MF": midfielder_features,
    "FW": forward_features,
}


# ============================================================
# NORMALIZATION
# ============================================================

scalers = {}

for position, features in position_features.items():
    valid_rows = df[features].dropna()

    scaler = StandardScaler()
    scaler.fit(valid_rows)

    scalers[position] = scaler


# ============================================================
# CHECK
# ============================================================

if __name__ == "__main__":
    print("ScoutIQ feature engineering complete!")
    print(f"Players/seasons: {len(df)}")

    print("\nFeatures:")
    print(f"GK: {len(goalkeeper_features)}")
    print(f"DF: {len(defender_features)}")
    print(f"MF: {len(midfielder_features)}")
    print(f"FW: {len(forward_features)}")

    print("\nNormalization complete!")