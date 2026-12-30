import sys
from pathlib import Path

# Add backend to path if run from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))

from constraints import ConstraintError
from parser import create_scout_request_from_text
from scout import (
    scout_players,
    ReferencePlayerNotFoundError,
    AmbiguousReferencePlayerError,
)


def run_cli():
    user_input = input("Describe the player you're looking for:\n> ")

    print("\n🔎 Scouting...\n")

    try:
        request, parsed = create_scout_request_from_text(user_input)
    except ConstraintError as exc:
        print(exc)
        return
    if parsed.unsupported_requirements:
        print("Not applied — " + ", ".join(parsed.unsupported_requirements))
    if parsed.preferred_foot:
        print(f"FIFA preferred foot — {parsed.preferred_foot}. Unknown values excluded.")

    try:
        results = scout_players(
            request,
            number_of_players=10
        )
    except (ReferencePlayerNotFoundError, AmbiguousReferencePlayerError) as exc:
        print(f"⚠️ {exc}\n")
        return

    if results.attrs.get("notice"):
        print(results.attrs["notice"])
    if results.empty:
        print("No players matched. No filters were relaxed.")
        return

    display_columns = [
        "player",
        "team",
        "league",
        "age",
        "pos",
        "scout_score",
    ]

    if "quality_score" in results.columns:
        display_columns.append("quality_score")
    if "suitability_score" in results.columns:
        display_columns.append("suitability_score")
    if "reference_similarity" in results.columns:
        display_columns.append("reference_similarity")
    if "reference_cosine" in results.columns:
        display_columns.append("reference_cosine")
    if "reference_season" in results.columns:
        display_columns.append("reference_season")

    display = results[display_columns].copy()

    display["scout_score"] = (
        display["scout_score"] * 100
    ).round(1)

    for score_col in ("quality_score", "suitability_score", "reference_similarity"):
        if score_col in display.columns:
            display[score_col] = (display[score_col] * 100).round(1)

    if "reference_cosine" in display.columns:
        display["reference_cosine"] = (
            display["reference_cosine"]
        ).round(3)

    display = display.rename(columns={
        "player": "Player",
        "team": "Club",
        "league": "League",
        "age": "Age",
        "pos": "Position",
        "scout_score": "ScoutIQ Score",
        "quality_score": "Quality",
        "suitability_score": "Suitability",
        "reference_similarity": "Style Sim (0-100)",
        "reference_cosine": "Cosine (-1..1)",
        "reference_season": "Ref Season",
    })

    print("🏆 SCOUTIQ RECOMMENDATIONS")
    print("-" * 90)
    print(display.to_string(index=False))
    if "Style Sim (0-100)" in display.columns:
        print("\nNote: Style Sim uses angular cosine similarity (100 = identical direction, 50 = orthogonal, 0 = opposite).")
    print()


if __name__ == "__main__":
    run_cli()