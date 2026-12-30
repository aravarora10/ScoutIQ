import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Ensure backend modules can be imported regardless of working directory
sys.path.insert(0, str(Path(__file__).resolve().parent))

from constraints import ConstraintError
from parser import create_scout_request_from_text
from explanations import EVIDENCE_FIELDS, explain
from request import role_profiles, default_priorities
from scout import (
    all_seasons_df,
    df as latest_df,
    latest_season,
    resolve_reference_player,
    scout_players,
    ReferencePlayerNotFoundError,
    AmbiguousReferencePlayerError,
)


app = FastAPI(title="ScoutIQ API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ScoutInput(BaseModel):
    request: str = Field(..., min_length=1, max_length=1000)


# Rankings omit biographical columns. Resolve them once, without relying
# on player ID alone (the source has known ID collisions).
_IDENTITIES = {}
for _row in latest_df[["player", "team", "ss_player_id", "nation", "born"]].itertuples(index=False):
    _key = (_row.player, _row.team)
    _identity = (int(_row.ss_player_id) if pd.notna(_row.ss_player_id) else None,
                 _row.nation, _row.born)
    if _IDENTITIES.setdefault(_key, _identity) != _identity:
        _IDENTITIES[_key] = (None, None, None)

_PLAYER_STATS_FIELDS = [
    # Totals & context
    "minutes",
    "ss_goals",
    "ss_assists",
    "ss_rating",
    # Core per-90 & efficiency
    "goals_p90",
    "assists_p90",
    "np_xg_p90",
    "xa_p90",
    "xg_chain_p90",
    "xg_buildup_p90",
    "shots_p90",
    "shots_on_target_p90",
    "key_passes_p90",
    "big_chances_created_p90",
    "accurate_passes_p90",
    "opp_half_pass_share",
    "final_third_pass_share",
    "own_half_pass_share",
    "long_ball_share",
    "cross_share",
    "inside_box_shot_share",
    "accurate_crosses_p90",
    "accurate_long_balls_p90",
    "accurate_chipped_passes_p90",
    "dribble_attempts_p90",
    "successful_dribbles_p90",
    "tackles_won_p90",
    "interceptions_p90",
    "ball_recoveries_p90",
    "clearances_p90",
    "blocked_shots_p90",
    "ground_duels_won_p90",
    "aerial_duels_won_p90",
    "touches_p90",
    "possession_lost_p90",
    "dispossessed_p90",
    "fouled_p90",
    "fouls_p90",
    "distance_p90",
    "sprints_p90",
    "ss_topSpeed",
    # Percentages
    "ss_accuratePassesPercentage",
    "ss_accurateLongBallsPercentage",
    "ss_accurateCrossesPercentage",
    "ss_successfulDribblesPercentage",
    "ss_groundDuelsWonPercentage",
    "ss_aerialDuelsWonPercentage",
    "ss_tacklesWonPercentage",
    # Goalkeeper
    "saves_p90",
    "goals_prevented_p90",
    "goals_conceded_p90",
    "save_pct",
    "inside_box_save_pct",
    "claim_success_pct",
    "sweep_success_pct",
    "parry_share",
    "high_claims_p90",
    "punches_p90",
    "runs_out_p90",
    "goal_kicks_p90",
]


_REPORT_FIELDS = sorted(set(_PLAYER_STATS_FIELDS) | EVIDENCE_FIELDS)


def _json_safe(value: Any) -> Any:
    """Recursively convert NaN/Inf/NA and numpy scalars into JSON-safe Python values."""
    if value is None:
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        fval = float(value)
        return None if (math.isnan(fval) or math.isinf(fval)) else fval
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _build_ranking_record(row: pd.Series) -> dict[str, Any]:
    player_name = _json_safe(row.get("player"))
    team_name = _json_safe(row.get("team"))
    player_id, nation, born = _IDENTITIES.get((player_name, team_name), (None, None, None))

    style_sim = _json_safe(row.get("reference_similarity")) if "reference_similarity" in row.index else None
    ref_cos = _json_safe(row.get("reference_cosine")) if "reference_cosine" in row.index else None
    ref_season = _json_safe(row.get("reference_season")) if "reference_season" in row.index else None

    overall = _json_safe(row.get("scout_score"))
    role_fit = _json_safe(row.get("role_fit"))
    quality_score = _json_safe(row.get("quality_score"))
    suitability_score = _json_safe(row.get("suitability_score"))

    return {
        "id": player_id,
        "player": player_name,
        "nation": _json_safe(nation),
        "born": _json_safe(born),
        "team": team_name,
        "league": _json_safe(row.get("league")),
        "age": _json_safe(row.get("age")),
        "pos": _json_safe(row.get("pos")),
        "search_mode": _json_safe(row.get("search_mode")),
        "scout_score": overall,
        "scores": {
            "overall": overall,
            "role_fit": role_fit,
            "quality_score": quality_score,
            "suitability_score": suitability_score,
            "style_similarity": style_sim,
            "reference_cosine": ref_cos,
            "reference_season": ref_season,
        },
    }


def _deduplicated_players_for_search() -> pd.DataFrame:
    sorted_df = all_seasons_df.sort_values(by=["season", "minutes"], ascending=False)
    return sorted_df.drop_duplicates(subset=["ss_player_id"], keep="first")


_SEARCH_INDEX_DF = _deduplicated_players_for_search()


@app.get("/")
def home():
    return {"message": "ScoutIQ API is running"}


@app.get("/health")
def health():
    return _json_safe({
        "status": "ok",
        "latest_season": int(latest_season),
        "eligible_players": int(_SEARCH_INDEX_DF["ss_player_id"].nunique()),
        "latest_season_rows": int(len(latest_df)),
    })


@app.get("/roles")
def list_roles():
    roles = []
    for role_id, profile in role_profiles.items():
        roles.append({
            "id": role_id,
            "label": role_id.replace("_", " ").title(),
            "position": profile["position"],
            "max_age": profile["max_age"],
            "default_priorities": _json_safe(default_priorities.get(role_id, {})),
        })
    return {"roles": roles}


@app.get("/players/search")
def search_players(
    q: str = Query(..., min_length=1, max_length=100, description="Case-insensitive player name query"),
    limit: int = Query(default=15, ge=1, le=50),
):
    query = q.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Search query must not be empty.")

    mask = _SEARCH_INDEX_DF["player"].str.lower().str.contains(query.lower(), regex=False, na=False)
    matches = _SEARCH_INDEX_DF[mask].sort_values(by=["season", "minutes"], ascending=False).head(limit)

    results = [
        {
            "id": int(row["ss_player_id"]),
            "player": _json_safe(row["player"]),
            "team": _json_safe(row["team"]),
            "league": _json_safe(row["league"]),
            "pos": _json_safe(row["pos"]),
            "age": _json_safe(row["age"]),
            "season": _json_safe(row["season"]),
            "minutes": _json_safe(row["minutes"]),
        }
        for _, row in matches.iterrows()
    ]
    return {"query": query, "count": len(results), "players": results}


@app.get("/players/{player_id}")
def get_player(player_id: int):
    matches = all_seasons_df[all_seasons_df["ss_player_id"] == player_id]
    if matches.empty:
        raise HTTPException(status_code=404, detail=f"Player with id '{player_id}' was not found.")

    ordered = matches.sort_values(by=["season", "minutes"], ascending=False)
    latest_row = ordered.iloc[0]

    stats = {
        field: _json_safe(latest_row[field])
        for field in _PLAYER_STATS_FIELDS
        if field in latest_row.index
    }

    season_history = [
        {
            "season": _json_safe(row["season"]),
            "team": _json_safe(row["team"]),
            "league": _json_safe(row["league"]),
            "pos": _json_safe(row["pos"]),
            "age": _json_safe(row["age"]),
            "minutes": _json_safe(row["minutes"]),
            "goals": _json_safe(row.get("ss_goals")),
            "assists": _json_safe(row.get("ss_assists")),
            "rating": _json_safe(row.get("ss_rating")),
        }
        for _, row in ordered.iterrows()
    ]

    return _json_safe({
        "id": int(player_id),
        "player": latest_row["player"],
        "preferred_foot": latest_row.get("fifa_foot"),
        "nation": latest_row["nation"],
        "born": latest_row["born"],
        "team": latest_row["team"],
        "league": latest_row["league"],
        "pos": latest_row["pos"],
        "age": latest_row["age"],
        "season": latest_row["season"],
        "minutes": latest_row["minutes"],
        "stats": stats,
        "season_history": season_history,
    })


@app.post("/scout")
def scout(input_data: ScoutInput):
    prompt_text = input_data.request.strip()
    if not prompt_text:
        raise HTTPException(status_code=400, detail="Scouting request must not be empty.")

    try:
        request, parsed = create_scout_request_from_text(prompt_text)
    except ConstraintError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="The AI parser couldn’t process your request. Please try again in a moment.",
        ) from exc

    try:
        trace = {}
        results = scout_players(request, number_of_players=10, trace=trace)
    except ReferencePlayerNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AmbiguousReferencePlayerError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    rankings = [_build_ranking_record(row) for _, row in results.iterrows()]
    effective_mode = rankings[0]["search_mode"] if rankings else request.get("search_mode")

    ref_row = None
    reference_player_payload = None
    ref_name = request.get("player_reference")
    if ref_name:
        ref_row = resolve_reference_player(ref_name, all_seasons_df)
        reference_player_payload = {
            "id": int(ref_row["ss_player_id"]) if "ss_player_id" in ref_row.index and pd.notna(ref_row["ss_player_id"]) else None,
            "player": _json_safe(ref_row.get("player")),
            "preferred_foot": ref_row.get("fifa_foot"),
            "nation": _json_safe(ref_row.get("nation")),
            "born": _json_safe(ref_row.get("born")),
            "team": _json_safe(ref_row.get("team")),
            "league": _json_safe(ref_row.get("league")),
            "pos": _json_safe(ref_row.get("pos")),
            "age": _json_safe(ref_row.get("age")),
            "season": _json_safe(ref_row.get("season")),
            "minutes": _json_safe(ref_row.get("minutes")),
            "stats": {k: ref_row.get(k) for k in _REPORT_FIELDS},
        }

    parsed_payload = (
        parsed.model_dump() if hasattr(parsed, "model_dump") else parsed
    )

    context = explain(rankings, results, trace, request, parsed_payload, ref_row, _REPORT_FIELDS)
    return _json_safe({
        "explanation": context,
        "parsed_request": parsed_payload,
        "resolved_criteria": request,
        "search_mode": effective_mode,
        "reference_player": reference_player_payload,
        "count": len(rankings),
        "rankings": rankings,
    })
