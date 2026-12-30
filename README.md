# ScoutIQ

ScoutIQ turns a football scouting question into a ranked shortlist. Ask for a role, describe a replacement or compare playing styles. Every recommendation includes the statistics and weighted contributions behind its score.

> **Source release.** The frontend builds on its own. Running the API and the regression suite requires a separately authorised local dataset. Live natural-language search also requires a server-side Gemini key. Read [Data sources and permissions](DATA_SOURCES.md) first.

## What you can explore

- Search eleven roles across five European leagues. Combine age, season totals, per-90 thresholds, preferred foot and playing traits.
- Compare players with a named reference, including historical references. Switch between compact cards and a sortable table without another model request.
- Inspect strengths, weaknesses, reference comparisons, season history, positional evidence and the mathematics behind each recommendation.

Try “Find a player similar to Mohamed Salah, under 28, with at least 1,000 minutes, strong finishing, chance creation and ball carrying.” Check the interpreted criteria before using the results.

## ScoutIQ V1.1

| Position group | Supported roles |
| --- | --- |
| Goalkeepers | Goalkeeper |
| Defenders | Centre-back, ball-playing centre-back, fullback |
| Midfielders | Defensive midfielder, deep-lying playmaker, box-to-box midfielder, creative midfielder |
| Forwards | Winger, inside forward, striker |

Try “Find a deep-lying playmaker similar to Pedri, under 28, with at least 5 assists and 1,500 minutes.” The deep-lying playmaker profile uses passing volume, distribution, buildup and ball retention as proxies for the role.

- **Request validation.** ScoutIQ checks numerical limits against the prompt and asks for clarification when bounds conflict. Roles have no default age cap. Words such as “young” can still produce a visible age range.
- **Reference lookup.** Exact names take priority. Matching also handles differences in case and accents, plus unique partial names such as “Salah”. Ambiguous matches produce suggestions.
- **Role eligibility.** Naming a role screens candidates in every search mode. A style search without a named role keeps the broader comparison group. If no candidate qualifies, ScoutIQ reports that outcome without relaxing the filters.
- **Score explanations.** Cards highlight requested statistics, role metrics and points contributed to the overall score. A warning appears when no eligible candidate scores above neutral for style similarity.

## Architecture

| Layer | Responsibility |
| --- | --- |
| [React client](frontend/src) | TypeScript, Vite and Tailwind. Presents applied criteria, warnings, profiles and score explanations. |
| [FastAPI](backend/api.py) | Validates requests and serves rankings, player profiles and health information. |
| [Parser](backend/parser.py) | Gemini converts the prompt to a structured request. Successful parses use a bounded process-local cache. |
| [Engine](backend/scout.py) | pandas, NumPy and scikit-learn handle eligibility, reference lookup, normalization and deterministic ranking. |
| [Explanations](backend/explanations.py) | Uses the actual scoring trace and observed statistics to generate evidence without another model call. |

The CSV loads at backend startup. No database or external image service is required. The public build uses local flags, player silhouettes and neutral shields. Optional private imagery is excluded from Git.

## Local setup

Tested on macOS arm64 with Python 3.14.5, Node.js 26.0.0 and npm 11.12.1. Run commands from the repository root. These examples use a POSIX shell.

### Frontend

```sh
npm --prefix frontend ci
npm --prefix frontend run build
npm --prefix frontend run dev
```

Open [localhost:5173](http://localhost:5173). The client defaults to the API on port 8000. To override the URL, copy [frontend/.env.example](frontend/.env.example) to `frontend/.env.local` and restart Vite. All `VITE_` values are public.

### Backend

1. Check your usage rights and place the matching file at `data/player_seasons.csv`. Verify the checksum in [DATA_SOURCES.md](DATA_SOURCES.md).
2. Create an isolated environment and install the pinned dependencies.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

3. For live searches, copy [.env.example](.env.example) to `.env` in the project root if absent. Set `GEMINI_API_KEY` there. The optional `GEMINI_MODEL` defaults to `gemini-3.1-flash-lite`. Check model availability, terms and quota before use. Keep credentials out of client configuration.
4. Start the API in a separate terminal.

```sh
.venv/bin/uvicorn api:app --app-dir backend --host 127.0.0.1 --port 8000
```

Check [health](http://127.0.0.1:8000/health) or open the [interactive API documentation](http://127.0.0.1:8000/docs). Submitting a live search sends the request text to Google. Avoid confidential or sensitive prompts.

### Tests and dependency files

```sh
GEMINI_API_KEY=offline-test .venv/bin/python -m unittest discover -s tests -v
```

Tests use local data and mock provider calls. The placeholder satisfies client initialization. Four optional asset checks require private inventories and skip on a public checkout. Keep test logs private because they can contain rankings.

[requirements.in](requirements.in) lists direct dependencies. [requirements.txt](requirements.txt) pins the resolved environment. [requirements-assets.txt](requirements-assets.txt) adds Pillow for optional offline asset work. Collection utilities are outside the app startup path and are unnecessary for setup. The frontend uses [package-lock.json](frontend/package-lock.json).

## How ranking works

The engine selects the latest eligible season with a 630-minute minimum. Age, preferred foot and statistical thresholds narrow eligibility while the unfiltered comparison population stays fixed. An explicit foot filter excludes unknown values. Role screening uses position evidence and statistical proxies. Wide roles also admit midfielders with supporting wide-position labels.

Style similarity compares weighted standardized features using angular similarity. A score of 50 is neutral. Role and trait fit use percentiles of weighted priorities. Performance compares role-specific outcomes with peers. Suitability measures how closely a statistical profile fits the role.

| Search | Style | Suitability | Role fit | Performance | Traits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Role | — | — | 100% | — | — |
| Role with traits | — | — | 70% | — | 30% |
| Style | 55% | 15% | 15% | 15% | — |
| Style with traits | 45% | 12% | 15% | 13% | 15% |
| Replacement | 38% | 15% | 25% | 22% | — |
| Replacement with traits | 30% | 13% | 22% | 20% | 15% |

The [weight definitions](backend/similarity.py) describe the starting blend. Unavailable components redistribute their weight. Individual missing values may use median estimates. Role and replacement searches apply a [positional multiplier](backend/compatibility.py) once after blending. Missing or contradictory evidence is neutral. Profiles show the effective weights and adjusted contributions before display rounding.

## Limits and responsible use

- The input covers 2024/25 and 2025/26. Rankings describe a specific request and do not predict transfer success. League strength is unadjusted.
- Broad position tags and supplementary FIFA metadata cannot verify tactical deployment. Wing side is unsupported. Some traits use proxies and the parser can miss constraints.
- The development API allows local frontend origins and has no public authentication or per-user quota enforcement. Review access controls, provider terms, data permissions and usage limits before hosting. The browser timeout is 15 seconds.
- Build any distribution from a clean checkout. Ignored local files can still enter Vite output.

## Licensing

Original ScoutIQ code is provided under the [MIT licence](LICENSE). Provider data, third-party assets and dependencies have separate terms. See [Data sources](DATA_SOURCES.md), [Asset licences](ASSET_LICENSES.md) and [Third-party notices](THIRD_PARTY_NOTICES.md).
