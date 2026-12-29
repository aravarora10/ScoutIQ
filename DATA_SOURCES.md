# Football data and permissions

ScoutIQ reads a user-supplied file at `data/player_seasons.csv`. The public source tree omits the CSV, provider-derived exports, private identity indexes, collection manifests and screenshots of results. The application does not download the dataset.

## Identifying the input

| Property | Verified value |
| --- | --- |
| Upstream | [m-mahadi/top5-football-dataset](https://github.com/m-mahadi/top5-football-dataset) |
| Revision | [8940299c2c56c2c0932d3caf292336f5e1689893](https://github.com/m-mahadi/top5-football-dataset/tree/8940299c2c56c2c0932d3caf292336f5e1689893) |
| Path inside that revision | `data/master/player_seasons.csv` |
| SHA-256 | `72faf86d45f32eed6d7154f4d213c1e5732ce7712f234f9ba4c23eaac3fa6543` |
| Size | 6,998,469 bytes, 5,693 player-season rows, 220 columns |
| Seasons | 2024/25 (2,854 rows), 2025/26 (2,839 rows) |
| Competitions | Premier League, La Liga, Serie A, Bundesliga and Ligue 1 |

The downloaded archive's origin and commit identified the source. A byte comparison matched the archived master CSV exactly. Later upstream versions can differ. If you have an authorised copy, check it from the project root with `shasum -a 256 data/player_seasons.csv`. Do not overwrite the original to resolve a mismatch.

## Rights and limitations

The [upstream licensing statement](https://github.com/m-mahadi/top5-football-dataset/blob/8940299c2c56c2c0932d3caf292336f5e1689893/README.md#licence-and-terms) applies MIT to its scripts. The author expressly leaves data rights with the providers. Public availability and the stated research and educational purpose do not establish a grant to redistribute the table.

| Provider | Examples | Status for ScoutIQ |
| --- | --- | --- |
| FBref / Sports Reference | Basic statistics and playing time | [Terms](https://www.sports-reference.com/termsofuse.html) and [data policy](https://www.sports-reference.com/data_use.html) distinguish individual-page use from bulk reuse. No bulk permission verified. |
| Understat | Expected goals and shot metrics | No redistribution grant verified. |
| Sofascore | Passing, duels, physical measures and identifiers | [Terms, sections 2.6–2.9](https://www.sofascore.com/terms-and-conditions) restrict extraction, reuse and publication of database material, subject to applicable law. No express consent verified. |
| SoFIFA / EA Sports FC 26 | Preferred foot, positions and ratings | No redistribution grant verified. The source describes a single snapshot joined across seasons. These fields are supplementary estimates. |

Obtain appropriate permission before using the data. Review public display, API responses, derived outputs and screenshots separately before distribution. Private storage alone does not settle these rights. ScoutIQ's MIT licence conveys no rights to provider material.
