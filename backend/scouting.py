from pathlib import Path
import pandas as pd

if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent
    DATA_PATH = BASE_DIR / "data" / "player_seasons.csv"

    # Load the player data
    df = pd.read_csv(DATA_PATH)

    # Latest season
    latest_season = df["season"].max()

    # Find Manchester City players
    city_players = df[
        (df["team"] == "Manchester City") &
        (df["season"] == latest_season)
    ]

    print("ScoutIQ loaded!")
    print(f"Latest season: {latest_season}")
    print("\nManchester City players:")
    print(
        city_players[
            ["player", "pos", "age", "us_minutes", "np_xg_p90", "xa_p90"]
        ].to_string(index=False)
    )