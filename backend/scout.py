from functools import lru_cache
from compatibility import compatibility
from names import matching_names
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity

from features import (
    df as all_seasons_df,
    position_features,
    negative_features,
    PROXY_FEATURE_NOTES,
)
from similarity import (
    weights as scouting_weights,
    ROLE_CONFIGS,
    SEARCH_MODE_WEIGHTS,
    Z_SCORE_CLIP,
    apply_sqrt_feature_weights,
    winsorize_zscores,
)
from request import create_request


# ============================================================
# LATEST SEASON
# ============================================================

latest_season = all_seasons_df["season"].max()

df = all_seasons_df[
    (all_seasons_df["season"] == latest_season) &
    (all_seasons_df["minutes"] >= 630)
].copy()


# ============================================================
# EXCEPTIONS
# ============================================================

class ReferencePlayerNotFoundError(ValueError):
    """Raised when a requested reference player is not found in the eligible dataset."""


class AmbiguousReferencePlayerError(ValueError):
    """Raised when a reference player name matches multiple distinct players."""


# ============================================================
# FEATURE GROUPS
# ============================================================

feature_groups = {

    "goalkeeping": [
        # Efficiency-based shot-stopping (saves_p90 excluded as shot volume faced)
        "save_pct",
        "inside_box_save_pct",
        "goals_prevented_p90",
        "claim_success_pct",
        "sweep_success_pct",
        "high_claims_p90",
        "punches_p90",
        "runs_out_p90",
        "goal_kicks_p90",
    ],

    # ========================================================
    # DEFENDING
    # ========================================================

    "defending": [
        "tackles_won_p90",
        "interceptions_p90",
        "ground_duels_won_p90",
        "aerial_duels_won_p90",
        "clearances_p90",
        "blocked_shots_p90",
        "ball_recoveries_p90",

        "ss_groundDuelsWonPercentage",
        "ss_aerialDuelsWonPercentage",
        "ss_tacklesWonPercentage",
    ],


    # ========================================================
    # PASSING
    # ========================================================

    "passing": [
        "passes_p90",
        "accurate_passes_p90",

        "accurate_own_half_passes_p90",
        "accurate_opposition_half_passes_p90",
        "accurate_final_third_passes_p90",

        "accurate_long_balls_p90",
        "total_long_balls_p90",

        "ss_accuratePassesPercentage",
        "ss_accurateLongBallsPercentage",
    ],


    # ========================================================
    # PROGRESSION
    # ========================================================

    "progression": [
        "successful_dribbles_p90",
        "touches_p90",
        "possession_won_p90",

        "accurate_opposition_half_passes_p90",
        "accurate_final_third_passes_p90",

        "ss_successfulDribblesPercentage",
    ],


    # ========================================================
    # POSSESSION
    # ========================================================

    "possession": [
        "touches_p90",
        "possession_won_p90",
        "possession_lost_p90",
        "dispossessed_p90",

        "ground_duels_won_p90",
        "ss_groundDuelsWonPercentage",
    ],


    # ========================================================
    # CHANCE CREATION
    # ========================================================

    "creation": [
        "key_passes_p90",
        "assists_p90",
        "xa_p90",
        "big_chances_created_p90",
        "pass_to_assist_p90",
    ],


    # ========================================================
    # ATTACKING
    # ========================================================

    "attacking": [
        "goals_p90",
        "np_xg_p90",
        "xa_p90",
        "shots_p90",
        "shots_on_target_p90",

        "goals_inside_box_p90",
        "goals_outside_box_p90",

        "shots_inside_box_p90",
        "shots_outside_box_p90",
    ],


    # ========================================================
    # PHYSICAL
    # ========================================================

    "physical": [
        "distance_p90",
        "sprints_p90",
        "ss_topSpeed",
    ],


    # ========================================================
    # DISCIPLINE
    # ========================================================

    "discipline": [
        "fouls_p90",
        "fouled_p90",
        "yellow_cards_p90",
        "red_cards_p90",
    ],
}

trait_feature_groups = {

    "finishing": [
        "goals_p90",
        "np_xg_p90",
        "shots_on_target_p90",
        "goals_inside_box_p90",
    ],

    "aerial_dominance": [
        "aerial_duels_won_p90",
        "ss_aerialDuelsWonPercentage",
    ],

    "physical_strength": [
        "ground_duels_won_p90",
        "aerial_duels_won_p90",
        "ss_groundDuelsWonPercentage",
        "ss_aerialDuelsWonPercentage",
    ],

    "hold_up_play": [
        "aerial_duels_won_p90",
        "ground_duels_won_p90",
        "touches_p90",
        "possession_lost_p90",
        "dispossessed_p90",
    ],

    "ball_progression": [
        "successful_dribbles_p90",
        "accurate_opposition_half_passes_p90",
        "accurate_final_third_passes_p90",
    ],

    "chance_creation": [
        "key_passes_p90",
        "assists_p90",
        "xa_p90",
        "big_chances_created_p90",
    ],

    "press_resistance": [
        "dispossessed_p90",
        "possession_lost_p90",
        "touches_p90",
        "ground_duels_won_p90",
    ],

    "defensive_duels": [
        "tackles_won_p90",
        "ground_duels_won_p90",
        "aerial_duels_won_p90",
        "ss_groundDuelsWonPercentage",
    ],

    "passing_quality": [
        "accurate_passes_p90",
        "ss_accuratePassesPercentage",
    ],

    "ball_carrying": [
        "successful_dribbles_p90",
        "touches_p90",
    ],

    # Goalkeeper traits

    "shot_stopping": [
        "saves_p90",
        "goals_prevented_p90",
    ],

    "distribution": [
        "accurate_passes_p90",
        "accurate_long_balls_p90",
        "ss_accuratePassesPercentage",
        "ss_accurateLongBallsPercentage",
    ],

    "sweeping": [
        "touches_p90",
        "passes_p90",
        "accurate_opposition_half_passes_p90",
    ],

    "cross_claiming": [
        "high_claims_p90",
        "punches_p90",
    ],
}

# negative_features is imported from features.py (single source of truth)

# ============================================================
# POSITION FEATURE GROUPS
# ============================================================


position_feature_groups = {

    "GK": [
        "goalkeeping",
        "passing",
        "possession",
        "progression",
    ],

    "DF": [
        "defending",
        "passing",
        "progression",
        "possession",
        "creation",
    ],

    "MF": [
        "defending",
        "passing",
        "progression",
        "possession",
        "creation",
        "attacking",
    ],

    "FW": [
        "progression",
        "possession",
        "creation",
        "attacking",
    ],
}

# ============================================================
# REFERENCE PLAYER SIMILARITY (STABLE BASELINE ANGULAR COSINE)
# ============================================================

_default_position_baselines = {}


def _deduplicate_players(frame):
    """Select one row per player, preferring latest season and highest minutes."""
    sort_cols = []
    if "season" in frame.columns:
        sort_cols.append("season")
    if "minutes" in frame.columns:
        sort_cols.append("minutes")
    elif "ss_minutesPlayed" in frame.columns:
        sort_cols.append("ss_minutesPlayed")

    deduped = frame.sort_values(by=sort_cols, ascending=False) if sort_cols else frame
    return deduped.drop_duplicates(subset="player", keep="first")


def resolve_reference_player(reference_name, reference_df):
    """Resolve identity across seasons before choosing the most recent record."""
    names = matching_names(reference_name, reference_df["player"].dropna().unique())
    if not names:
        raise ReferencePlayerNotFoundError(
            f"Reference player '{reference_name}' was not found. Try another spelling or part of the name. "
            "Coverage requires 630+ minutes in 2024/25 or 2025/26 in the Premier League, "
            "La Liga, Serie A, Bundesliga or Ligue 1."
        )
    if len(names) > 1:
        options = ", ".join(names[:8])
        more = f" and {len(names) - 8} more" if len(names) > 8 else ""
        raise AmbiguousReferencePlayerError(
            f"Multiple players match '{reference_name}'. Please use a full name. "
            f"Suggestions: {options}{more}."
        )
    matches = reference_df[reference_df["player"].eq(names[0])]
    if "born" in matches and matches["born"].nunique() > 1:
        options = matches.drop_duplicates("born").dropna(subset=["born"])
        labels = [f"{row.player} ({row.get('team', 'club unavailable')}, born {row.born})"
                  for _, row in options.iterrows()]
        raise AmbiguousReferencePlayerError(
            f"Multiple players share this name. A name alone cannot distinguish them: {', '.join(labels)}."
        )

    if "season" in matches.columns:
        ref_season = matches["season"].max()
        latest_matches = matches[matches["season"] == ref_season].copy()
    else:
        latest_matches = matches.copy()

    if len(latest_matches) > 1:
        is_ambiguous = False

        if "age" in latest_matches.columns:
            ages = pd.to_numeric(latest_matches["age"], errors="coerce").dropna()
            if len(ages) > 1 and (ages.max() - ages.min()) > 1:
                is_ambiguous = True

        if not is_ambiguous:
            for col in ("ss_minutesPlayed", "ss_goals", "ss_totalPasses"):
                if col in latest_matches.columns:
                    vals = pd.to_numeric(latest_matches[col], errors="coerce").dropna()
                    if len(vals) > 1 and vals.nunique() > 1:
                        is_ambiguous = True
                        break

        if is_ambiguous:
            options = []
            for _, row in latest_matches.iterrows():
                parts = [str(row.get("player", reference_name))]
                if "team" in row.index:
                    parts.append(str(row["team"]))
                if "league" in row.index:
                    parts.append(str(row["league"]))
                if "pos" in row.index:
                    parts.append(str(row["pos"]))
                if "age" in row.index and pd.notna(row["age"]):
                    parts.append(f"age {int(row['age'])}")
                if "season" in row.index:
                    parts.append(f"season {row['season']}")
                options.append(", ".join(parts))

            raise AmbiguousReferencePlayerError(
                f"Reference player '{reference_name}' is ambiguous and matches multiple "
                f"distinct players: {'; '.join(options)}."
            )

    sort_cols = []
    if "minutes" in latest_matches.columns:
        sort_cols.append("minutes")
    elif "ss_minutesPlayed" in latest_matches.columns:
        sort_cols.append("ss_minutesPlayed")

    if sort_cols:
        latest_matches = latest_matches.sort_values(by=sort_cols, ascending=False)

    return latest_matches.iloc[0]


WIDE_ROLES = {"winger", "inside_forward"}


def position_pool(frame, position, wide=False):
    """One eligibility rule for candidates, all normalizers and evidence."""
    mask = frame.pos.str.contains(position, na=False)
    if wide and position == "FW":
        labels = frame.reindex(columns=["fifa_best_position", "fifa_club_position"])
        wide_label = labels.isin(["LW", "RW", "LM", "RM"]).any(axis=1)
        mask |= (frame.pos.str.contains("MF", na=False) & wide_label
                 & ~labels.eq("GK").any(axis=1))
    return frame[mask]


def fit_position_baseline(baseline_df, position, features, feature_weights=None, wide=False):
    """
    Fit median imputation and StandardScaler on a stable, unfiltered position pool.
    """
    pool = baseline_df
    if "season" in pool.columns:
        target_season = pool["season"].max()
        pool = pool[pool["season"] == target_season]

    pool = position_pool(pool, position, wide)
    pool = _deduplicate_players(pool)

    valid_features = [f for f in features if f in pool.columns]
    if not valid_features or pool.empty:
        return None

    numeric_pool = pool[valid_features].apply(pd.to_numeric, errors="coerce")
    medians = numeric_pool.median().fillna(0.0)
    imputed_pool = numeric_pool.fillna(medians)

    scaler = StandardScaler()
    scaler.fit(imputed_pool)

    if feature_weights is None:
        weight_values = np.array([
            scouting_weights.get(feature, 1.0)
            for feature in valid_features
        ], dtype=float)
    else:
        weight_values = np.array([
            feature_weights.get(feature, 1.0)
            for feature in valid_features
        ], dtype=float)

    return {
        "features": valid_features,
        "medians": medians,
        "scaler": scaler,
        "weights": weight_values,
        "pool_z": winsorize_zscores(scaler.transform(imputed_pool)),
    }


def _get_position_baseline(
    position,
    features,
    baseline_df,
    default_features_used,
    cache_key=None,
    feature_weights=None,
    wide=False,
):
    key = cache_key if cache_key is not None else position
    if baseline_df is df and default_features_used:
        if key not in _default_position_baselines:
            _default_position_baselines[key] = fit_position_baseline(
                df, position, features, feature_weights=feature_weights, wide=wide
            )
        return _default_position_baselines[key]

    return fit_position_baseline(
        baseline_df, position, features, feature_weights=feature_weights, wide=wide
    )


def _weighted_cosine_and_angular_similarity(ref_vec, cand_vectors):
    """
    Compute raw weighted cosine similarity in [-1.0, 1.0] and angular similarity
    in [0.0, 1.0] via 1 - arccos(cos) / pi.
    """
    ref_vec = np.asarray(ref_vec, dtype=float).reshape(1, -1)
    cand_vectors = np.asarray(cand_vectors, dtype=float)

    raw_cos = cosine_similarity(ref_vec, cand_vectors)[0]
    raw_cos = np.nan_to_num(raw_cos, nan=0.0, posinf=1.0, neginf=-1.0)
    raw_cos = np.clip(raw_cos, -1.0, 1.0)

    angular_sim = 1.0 - (np.arccos(raw_cos) / np.pi)
    angular_sim = np.clip(angular_sim, 0.0, 1.0)

    return raw_cos, angular_sim


def _transform_with_baseline(frame, baseline):
    valid_features = baseline["features"]
    medians = baseline["medians"]
    scaler = baseline["scaler"]
    numeric = frame[valid_features].apply(pd.to_numeric, errors="coerce").fillna(medians)
    return winsorize_zscores(scaler.transform(numeric))


def resolve_search_mode(request):
    """Resolve effective search mode: role_search, stylistic, or replacement."""
    reference_name = request.get("player_reference")
    requested_mode = request.get("search_mode", "auto") or "auto"

    if not reference_name:
        return "role_search"

    if requested_mode in ("stylistic", "replacement"):
        return requested_mode

    return "replacement"


def calculate_role_quality_score(candidates, role, position, baseline_df=None):
    """
    Compute a filter-invariant [0.0, 1.0] execution/output quality score against
    the unfiltered position baseline using role-specific quality features.
    """
    if candidates.empty or role not in ROLE_CONFIGS:
        return pd.Series(dtype=float, index=candidates.index)

    if baseline_df is None:
        baseline_df = df

    quality_weights = ROLE_CONFIGS[role].get("quality_features", {})
    features = [f for f in quality_weights if f in candidates.columns and f in baseline_df.columns]
    if not features:
        return pd.Series(np.nan, index=candidates.index)

    baseline = _get_position_baseline(
        wide=role in WIDE_ROLES,
        position=position,
        features=features,
        baseline_df=baseline_df,
        default_features_used=(features == list(quality_weights.keys())),
        cache_key=("quality", role),
        feature_weights=quality_weights,
    )
    if baseline is None:
        return pd.Series(np.nan, index=candidates.index)

    signs = np.array([
        -1.0 if f in negative_features else 1.0
        for f in baseline["features"]
    ], dtype=float)
    w = np.maximum(baseline["weights"], 0.0)
    w_sum = w.sum()
    if w_sum <= 0:
        return pd.Series(np.nan, index=candidates.index)

    pool_raw = ((baseline["pool_z"] * signs) * w).sum(axis=1) / w_sum
    cand_z = _transform_with_baseline(candidates, baseline)
    cand_raw = ((cand_z * signs) * w).sum(axis=1) / w_sum

    # Empirical percentile rank against the frozen unfiltered position baseline
    sorted_pool = np.sort(pool_raw)
    percentiles = np.searchsorted(sorted_pool, cand_raw, side="right") / len(sorted_pool)
    return pd.Series(np.clip(percentiles, 0.0, 1.0), index=candidates.index)


def calculate_role_suitability_score(candidates, role, position, baseline_df=None):
    """
    Compute a soft, continuous [0.0, 1.0] role-shape suitability score within the
    broad position group. Never excludes players or invents positional labels.
    """
    if candidates.empty or role not in ROLE_CONFIGS:
        return pd.Series(dtype=float, index=candidates.index)

    if baseline_df is None:
        baseline_df = df

    suit_weights = ROLE_CONFIGS[role].get("suitability_features", {})
    features = [f for f in suit_weights if f in candidates.columns and f in baseline_df.columns]
    if not features:
        return pd.Series(np.nan, index=candidates.index)

    baseline = _get_position_baseline(
        wide=role in WIDE_ROLES,
        position=position,
        features=features,
        baseline_df=baseline_df,
        default_features_used=(features == list(suit_weights.keys())),
        cache_key=("suitability", role),
        feature_weights=suit_weights,
    )
    if baseline is None:
        return pd.Series(np.nan, index=candidates.index)

    signed_w = baseline["weights"]
    w_norm = np.abs(signed_w).sum()
    if w_norm <= 0:
        return pd.Series(np.nan, index=candidates.index)

    cand_z = _transform_with_baseline(candidates, baseline)
    raw = (cand_z * signed_w).sum(axis=1) / w_norm
    soft_score = 0.5 * (1.0 + np.tanh(raw / 1.5))
    return pd.Series(np.clip(soft_score, 0.0, 1.0), index=candidates.index)


def _blend_components(components, weights_map, index, *, trace=None):
    """
    Combine named [0, 1] scoring Series using weights_map, dynamically redistributing
    weights whenever a component is inactive or entirely missing.
    """
    active = {}
    for name, weight in weights_map.items():
        if weight <= 0:
            continue
        series = components.get(name)
        if series is None or series.isna().all():
            continue
        active[name] = (series, float(weight))

    if not active:
        return pd.Series(0.0, index=index, dtype=float)

    total_w = sum(w for _, w in active.values())
    blended = pd.Series(0.0, index=index, dtype=float)
    for name, (series, w) in active.items():
        values = series.fillna(series.median())
        contribution = values * (w / total_w)
        blended += contribution
        if trace is not None:
            # Record the exact inputs used, including redistribution and imputation.
            trace[name] = (w / total_w, series, values, contribution)
    return blended


def calculate_reference_similarity(
    candidates,
    reference_name,
    position,
    reference_df=None,
    features=None,
    baseline_df=None,
    return_raw_cosine=False,
    role=None,
):
    """
    Compare candidate players to a reference player's statistical profile using
    linearly weighted (sqrt(w)) cosine similarity normalized on a stable, unfiltered
    position baseline with z-score winsorization.

    Returns angular similarity in [0.0, 1.0] computed as 1 - arccos(cos) / pi,
    preserving full discrimination across negative, orthogonal (0.5), and positive
    cosine values. When return_raw_cosine=True, returns (angular_sim, raw_cosine).
    """

    if not reference_name:
        zeros = pd.Series(0.0, index=candidates.index)
        return (zeros, zeros.copy()) if return_raw_cosine else zeros

    if reference_df is None:
        reference_df = all_seasons_df

    reference = resolve_reference_player(reference_name, reference_df)

    if candidates.empty:
        empty = pd.Series(dtype=float, index=candidates.index)
        return (empty, empty.copy()) if return_raw_cosine else empty

    role_cfg = ROLE_CONFIGS.get(role) if role else None
    feature_weights = None
    cache_key = position
    default_features_used = features is None

    if features is None:
        if role_cfg is not None:
            style_map = role_cfg["style_features"]
            features = list(style_map.keys())
            feature_weights = style_map
            cache_key = ("style", role)
        else:
            features = position_features.get(position, [])

    if baseline_df is None:
        if reference_df is all_seasons_df or reference_df is df:
            baseline_df = df
        else:
            baseline_df = reference_df

    # Only use features present in baseline, candidates, and reference
    candidate_features = [
        feature
        for feature in features
        if feature in candidates.columns
        and feature in reference.index
        and feature in baseline_df.columns
    ]

    if not candidate_features:
        zeros = pd.Series(0.0, index=candidates.index)
        return (zeros, zeros.copy()) if return_raw_cosine else zeros

    baseline = _get_position_baseline(
        wide=role in WIDE_ROLES,
        position=position,
        features=candidate_features,
        baseline_df=baseline_df,
        default_features_used=(default_features_used and candidate_features == features),
        cache_key=cache_key,
        feature_weights=feature_weights,
    )

    if baseline is None:
        zeros = pd.Series(0.0, index=candidates.index)
        return (zeros, zeros.copy()) if return_raw_cosine else zeros

    ref_frame = pd.DataFrame([reference[baseline["features"]].values], columns=baseline["features"])
    ref_z = _transform_with_baseline(ref_frame, baseline)
    cand_z = _transform_with_baseline(candidates, baseline)

    # Apply sqrt(w) so feature weights enter cosine similarity linearly (not squared)
    ref_vector = apply_sqrt_feature_weights(ref_z, baseline["weights"])
    cand_vectors = apply_sqrt_feature_weights(cand_z, baseline["weights"])

    raw_cos, angular_sim = _weighted_cosine_and_angular_similarity(
        ref_vector,
        cand_vectors,
    )

    sim_series = pd.Series(angular_sim, index=candidates.index)
    if return_raw_cosine:
        cos_series = pd.Series(raw_cos, index=candidates.index)
        return sim_series, cos_series

    return sim_series


# ============================================================
# STATISTICAL FILTERS COLUMN MAP
# ============================================================

STAT_COLUMN_MAP = {
    "goals": ["ss_goals", "goals"],
    "assists": ["ss_assists", "assists"],
    "minutes": ["minutes", "ss_minutesPlayed"],
    "key_passes_p90": ["key_passes_p90"],
    "xa_p90": ["xa_p90", "ss_expectedAssists_p90"],
    "goals_p90": ["goals_p90"],
    "successful_dribbles_p90": ["successful_dribbles_p90"],
    "tackles_p90": ["tackles_p90"],
    "interceptions_p90": ["interceptions_p90"],
    "aerial_duels_won_p90": ["aerial_duels_won_p90"],
}


# ============================================================
# SCOUTING ENGINE
# ============================================================

def _fit_population(source, position, wide):
    """One row per eligible player, before reference, age or statistical exclusions."""
    source = position_pool(source, position, wide)
    if 'season' in source:
        source = source[source.season == source.season.max()]
    pool = _deduplicate_players(source)
    columns = sorted({key for group in (feature_groups, trait_feature_groups)
                      for keys in group.values() for key in keys if key in pool})
    if pool.empty or not columns:
        return pool.index, None, None, None
    data = pool[columns].apply(pd.to_numeric, errors='coerce')
    medians = data.median().fillna(0.0)
    scaler = StandardScaler()
    z = pd.DataFrame(scaler.fit_transform(data.fillna(medians)), index=pool.index, columns=columns)
    return pool.index, z, medians, scaler


@lru_cache(maxsize=5)
def _default_population(position, wide):
    return _fit_population(df, position, wide)


def _stable_fit(candidates, source, baseline, position, priorities, excluded, traits, wide):
    """Reweight the same standardized population for each request, then select survivors."""
    index, z, medians, scaler = (_default_population(position, wide) if baseline is df
                                  else _fit_population(baseline, position, wide))
    if z is None:
        empty = pd.Series(np.nan, index=candidates.index)
        return empty, empty if traits else None

    # An explicit external baseline may have different row IDs from the candidates.
    external = source is not baseline
    if external:
        data = candidates.reindex(columns=z.columns).apply(pd.to_numeric, errors='coerce')
        other = pd.DataFrame(scaler.transform(data.fillna(medians)), columns=z.columns)
        z = pd.concat([z, other], ignore_index=True)

    def percentile(weights, groups, negative, clip):
        scores = pd.Series(0.0, index=z.index)
        for group, weight in weights.items():
            if not weight:
                continue
            keys = [k for k in groups.get(group, ()) if k in z and (not clip or k not in excluded)]
            if not keys:
                continue
            values = z[keys].to_numpy()
            if clip:
                values = winsorize_zscores(values)
            signs = [-1 if k in negative else 1 for k in keys]
            scores += (values * signs).mean(axis=1) * weight
        # A positive common trait-weight divisor does not affect ranks.
        if not external:
            return scores.rank(pct=True).loc[candidates.index]
        pool = np.sort(scores.iloc[:len(index)])
        raw = scores.iloc[len(index):]
        left = np.searchsorted(pool, raw, side='left')
        right = np.searchsorted(pool, raw, side='right')
        # Match pandas average ranks for ties, empirical CDF between observations.
        ranks = np.where(right > left, (left + right + 1) / 2, right)
        return pd.Series(ranks / len(pool), index=candidates.index)

    allowed = position_feature_groups.get(position, feature_groups)
    role_fit = percentile({k: v for k, v in priorities.items() if k in allowed},
                          feature_groups, negative_features, True)
    trait_fit = percentile(traits, trait_feature_groups,
                           {'possession_lost_p90', 'dispossessed_p90'}, False) if traits else None
    return role_fit, trait_fit


def scout_players(
    request,
    number_of_players=10,
    df_data=None,
    reference_df=None,
    baseline_df=None,
    *,
    trace=None,
):

    position = request["position"]
    max_age = request["age"]["max"]
    min_age = request["age"]["min"]
    priorities = request["priorities"]
    reference_name = request.get("player_reference")

    # Default priorities
    if priorities is None:
        priorities = {
            "defending": 0.20,
            "passing": 0.20,
            "possession": 0.20,
            "progression": 0.20,
            "attacking": 0.20,
        }

    # --------------------------------------------------------
    # RESOLVE DATA SOURCES & REFERENCE PLAYER
    # --------------------------------------------------------

    source_df = df if df_data is None else df_data
    ref_source_df = (
        reference_df
        if reference_df is not None
        else (all_seasons_df if df_data is None else source_df)
    )
    base_source_df = (
        baseline_df
        if baseline_df is not None
        else (df if df_data is None else source_df)
    )

    resolved_reference = None
    if reference_name:
        resolved_reference = resolve_reference_player(reference_name, ref_source_df)

    # --------------------------------------------------------
    # FILTER PLAYERS
    # --------------------------------------------------------

    role = request.get("role")
    wide = role in WIDE_ROLES
    candidates = position_pool(source_df, position, wide).copy()

    # Ensure filters apply to the latest season and select latest player-season record
    if "season" in candidates.columns:
        target_season = candidates["season"].max()
        candidates = candidates[candidates["season"] == target_season].copy()

    candidates = _deduplicate_players(candidates)
    eligibility = None
    if request.get("explicit_role"):
        from compatibility import role_mask
        eligibility = role_mask(candidates, role)

    if reference_name:
        candidates = candidates[
            candidates["player"].str.lower().str.strip()
            != resolved_reference["player"].lower().strip()
        ]

    if max_age is not None:
        candidates = candidates[
            candidates["age"] <= max_age
        ]

    if min_age is not None:
        candidates = candidates[
            candidates["age"] >= min_age
        ]

    foot = request.get("preferred_foot")
    if foot is not None:
        if foot not in ("Left", "Right"):
            raise ValueError("Preferred foot must be Left or Right.")
        candidates = (candidates[candidates["fifa_foot"].eq(foot)] if "fifa_foot" in candidates
                      else candidates.iloc[:0])

    # Apply hard statistical filters before scoring/ranking
    raw_filters = request.get("statistical_filters")
    if hasattr(raw_filters, "model_dump"):
        stat_filters = raw_filters.model_dump()
    elif isinstance(raw_filters, dict):
        stat_filters = raw_filters.copy()
    else:
        stat_filters = {}

    for stat in STAT_COLUMN_MAP:
        for prefix in ["min_", "max_"]:
            key = f"{prefix}{stat}"
            if key in request and stat_filters.get(key) is None:
                stat_filters[key] = request[key]

    if stat_filters.get("min_expected_assists_p90") is not None and stat_filters.get("min_xa_p90") is None:
        stat_filters["min_xa_p90"] = stat_filters["min_expected_assists_p90"]
    if stat_filters.get("max_expected_assists_p90") is not None and stat_filters.get("max_xa_p90") is None:
        stat_filters["max_xa_p90"] = stat_filters["max_expected_assists_p90"]

    for stat_name, col_candidates in STAT_COLUMN_MAP.items():
        min_val = stat_filters.get(f"min_{stat_name}")
        max_val = stat_filters.get(f"max_{stat_name}")

        if min_val is None and max_val is None:
            continue

        matched_col = None
        for col in col_candidates:
            if col in candidates.columns:
                matched_col = col
                break

        if not matched_col:
            raise ValueError(f"Cannot verify {stat_name} for these players.")

        series = pd.to_numeric(candidates[matched_col], errors="coerce")

        if min_val is not None:
            candidates = candidates[series.notna() & (series >= float(min_val))]
            series = pd.to_numeric(candidates[matched_col], errors="coerce")

        if max_val is not None:
            candidates = candidates[series.notna() & (series <= float(max_val))]

    search_mode = resolve_search_mode(request)
    before_role = len(candidates)
    if eligibility is not None:
        candidates = candidates.loc[eligibility.reindex(candidates.index)]

    result_columns = [
        "player",
        "team",
        "league",
        "age",
        "pos",
        "scout_score",
        "role_fit",
        "quality_score",
        "suitability_score",
        "search_mode",
    ]
    if reference_name:
        result_columns.extend([
            "reference_similarity",
            "reference_cosine",
            "reference_season",
        ])

    if candidates.empty:
        empty = pd.DataFrame(columns=result_columns)
        if before_role:
            label = role.replace('_', ' ')
            empty.attrs['notice'] = (
                f"{before_role} passed the other filters in the broad position group, "
                f"but none had sufficient evidence for {label}. No requirements were relaxed.")
        return empty

    # --------------------------------------------------------
    # CALCULATE QUALITY & ROLE SUITABILITY (FILTER-INVARIANT)
    # --------------------------------------------------------

    quality_score = calculate_role_quality_score(
        candidates, role, position, baseline_df=base_source_df
    )
    suitability_score = calculate_role_suitability_score(
        candidates, role, position, baseline_df=base_source_df
    )

    # Avoid double-counting quality_features inside role_fit when quality_score
    # is blended separately (stylistic / replacement modes).
    exclude_from_role_fit = set()
    if search_mode in ("stylistic", "replacement") and role in ROLE_CONFIGS:
        exclude_from_role_fit = set(ROLE_CONFIGS[role].get("quality_features", {}).keys())

    # --------------------------------------------------------
    # CALCULATE ROLE FIT
    # --------------------------------------------------------

    traits = {k: v for k, v in (request.get("trait_adjustments") or {}).items() if v > 0}
    role_fit, trait_fit = _stable_fit(candidates, source_df, base_source_df, position,
                                      priorities, exclude_from_role_fit, traits, wide)

    # --------------------------------------------------------
    # REFERENCE PLAYER SIMILARITY (ROLE-AWARE STYLE PROFILE)
    # --------------------------------------------------------

    reference_similarity = None
    reference_cosine = None

    if reference_name:
        reference_similarity, reference_cosine = calculate_reference_similarity(
            candidates,
            reference_name,
            position,
            reference_df=ref_source_df,
            baseline_df=base_source_df,
            return_raw_cosine=True,
            role=role,
        )

    # --------------------------------------------------------
    # COMBINE (CENTRALIZED SEARCH MODE WEIGHTS)
    # --------------------------------------------------------

    mode_key = "with_traits" if traits else "no_traits"
    weights_map = SEARCH_MODE_WEIGHTS[search_mode][mode_key]

    components = {
        "role_fit": role_fit,
        "trait_fit": trait_fit,
        "quality_score": quality_score,
        "suitability_score": suitability_score,
        "style_sim": reference_similarity,
    }

    final_score = _blend_components(components, weights_map, candidates.index, trace=trace)

    if search_mode != "stylistic":
        labels = candidates.reindex(columns=["pos", "fifa_best_position", "fifa_club_position"])
        factors = [compatibility(role, search_mode, pos, best, club)[1]
                   for pos, best, club in labels.itertuples(index=False, name=None)]
        final_score = final_score * np.asarray(factors)

    candidates["role_fit"] = role_fit
    candidates["quality_score"] = quality_score
    candidates["suitability_score"] = suitability_score
    candidates["search_mode"] = search_mode

    if reference_name:
        ref_season_value = (
            int(resolved_reference["season"])
            if resolved_reference is not None
            and "season" in resolved_reference.index
            and pd.notna(resolved_reference["season"])
            else None
        )
        candidates["reference_similarity"] = reference_similarity
        candidates["reference_cosine"] = reference_cosine
        candidates["reference_season"] = ref_season_value

    candidates["scout_score"] = final_score

    # --------------------------------------------------------
    # RESULTS
    # --------------------------------------------------------

    results = (
        candidates[result_columns]
        .sort_values("scout_score", ascending=False)
        .head(number_of_players)
    )

    if reference_name and reference_similarity.max() <= .5:
        results.attrs['notice'] = "No eligible player scored above neutral (50/100) for style similarity."
    print("\nScoutIQ Rankings:")
    print(results.to_string(index=False))

    return results


if __name__ == "__main__":
    request = create_request("striker")
    results = scout_players(request, number_of_players=10)
