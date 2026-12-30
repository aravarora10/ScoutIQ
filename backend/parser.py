from constraints import ground, named_role
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from functools import lru_cache
import httpx
from google.genai import errors
from google import genai
from dotenv import load_dotenv
from typing import Literal
from pydantic import BaseModel, Field, model_validator
import os
import re
import json
import time
from request import create_request, apply_parser_output
from scout import (ReferencePlayerNotFoundError, all_seasons_df,
                   resolve_reference_player, scout_players)


def find_player(player_name):
    try:
        return resolve_reference_player(player_name, all_seasons_df)
    except ReferencePlayerNotFoundError:
        return None


class PriorityAdjustments(BaseModel):
    goalkeeping: float = Field(default=0.0, ge=-0.20, le=0.20)
    defending: float = Field(default=0.0, ge=-0.20, le=0.20)
    passing: float = Field(default=0.0, ge=-0.20, le=0.20)
    progression: float = Field(default=0.0, ge=-0.20, le=0.20)
    possession: float = Field(default=0.0, ge=-0.20, le=0.20)
    creation: float = Field(default=0.0, ge=-0.20, le=0.20)
    attacking: float = Field(default=0.0, ge=-0.20, le=0.20)
    physical: float = Field(default=0.0, ge=-0.20, le=0.20)
    discipline: float = Field(default=0.0, ge=-0.20, le=0.20)

class TraitAdjustments(BaseModel):
    finishing: float = Field(default=0.0, ge=0.0, le=1.0)
    aerial_dominance: float = Field(default=0.0, ge=0.0, le=1.0)
    physical_strength: float = Field(default=0.0, ge=0.0, le=1.0)
    hold_up_play: float = Field(default=0.0, ge=0.0, le=1.0)
    ball_progression: float = Field(default=0.0, ge=0.0, le=1.0)
    chance_creation: float = Field(default=0.0, ge=0.0, le=1.0)
    press_resistance: float = Field(default=0.0, ge=0.0, le=1.0)
    defensive_duels: float = Field(default=0.0, ge=0.0, le=1.0)
    passing_quality: float = Field(default=0.0, ge=0.0, le=1.0)
    ball_carrying: float = Field(default=0.0, ge=0.0, le=1.0)
    shot_stopping: float = Field(default=0.0, ge=0.0, le=1.0)
    distribution: float = Field(default=0.0, ge=0.0, le=1.0)
    sweeping: float = Field(default=0.0, ge=0.0, le=1.0)
    cross_claiming: float = Field(default=0.0, ge=0.0, le=1.0)

class StatisticalFilters(BaseModel):
    min_goals: float | None = None
    max_goals: float | None = None
    min_assists: float | None = None
    max_assists: float | None = None
    min_minutes: float | None = None
    max_minutes: float | None = None
    min_key_passes_p90: float | None = None
    max_key_passes_p90: float | None = None
    min_xa_p90: float | None = None
    max_xa_p90: float | None = None
    min_goals_p90: float | None = None
    max_goals_p90: float | None = None
    min_successful_dribbles_p90: float | None = None
    max_successful_dribbles_p90: float | None = None
    min_tackles_p90: float | None = None
    max_tackles_p90: float | None = None
    min_interceptions_p90: float | None = None
    max_interceptions_p90: float | None = None
    min_aerial_duels_won_p90: float | None = None
    max_aerial_duels_won_p90: float | None = None

class ScoutRequest(BaseModel):
    role: Literal[
        "goalkeeper",
        "centre_back",
        "ball_playing_centre_back",
        "fullback",
        "defensive_midfielder",
        "box_to_box_midfielder",
        "deep_lying_playmaker",
        "creative_midfielder",
        "winger",
        "inside_forward",
        "striker",
    ]

    player_reference: str | None = None
    preferred_foot: Literal["Left", "Right"] | None = None
    unsupported_requirements: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def report_unknown_fields(cls, data):
        """Do not silently lose out-of-schema constraints in structured output."""
        if not isinstance(data, dict):
            return data
        warnings = list(data.get("unsupported_requirements") or [])
        for payload, schema in [(data, cls), (data.get("statistical_filters"), StatisticalFilters),
                                (data.get("trait_adjustments"), TraitAdjustments),
                                (data.get("priority_adjustments"), PriorityAdjustments)]:
            if isinstance(payload, dict):
                for key, value in payload.items():
                    if key not in schema.model_fields and value is not None:
                        warnings.append(f"{key.replace('_', ' ')} = {value}")
        return {**data, "unsupported_requirements": warnings}


    search_mode: Literal[
        "auto",
        "role_search",
        "stylistic",
        "replacement",
    ] = "auto"

    age_preference: Literal[
        "young",
        "prime",
        "experienced",
        "any",
    ] = "any"

    min_age: int | None = Field(default=None, ge=16, le=40)
    max_age: int | None = Field(default=None, ge=16, le=40)

    priority_adjustments: PriorityAdjustments = Field(default_factory=PriorityAdjustments)
    trait_adjustments: TraitAdjustments = Field(default_factory=TraitAdjustments)
    statistical_filters: StatisticalFilters = Field(default_factory=StatisticalFilters)



load_dotenv()
DEFAULT_MODEL = "gemini-3.1-flash-lite"

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options={"retry_options": {"attempts": 1}, "headers": {"X-Server-Timeout": "60"}},
)


ALLOWED_ROLES = [
    "goalkeeper",
    "centre_back",
    "ball_playing_centre_back",
    "fullback",
    "defensive_midfielder",
    "box_to_box_midfielder",
    "deep_lying_playmaker",
    "creative_midfielder",
    "winger",
    "inside_forward",
    "striker",
]


PARSE_SECONDS = 14
ATTEMPT_SECONDS = 8
_workers = ThreadPoolExecutor(max_workers=8, thread_name_prefix="gemini")


def _generate(prompt, model, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    config = {
        "http_options": {"timeout": max(1, int(remaining * 1000))},
        "response_mime_type": "application/json",
        "response_schema": ScoutRequest,
        "max_output_tokens": 2048,
    }
    if model == "gemini-3.8-flash":
        config["thinking_config"] = {"thinking_level": "LOW"}
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    if not isinstance(response.parsed, ScoutRequest):
        raise ValueError("Invalid structured response")
    return response.parsed


def call_gemini(prompt, model):
    deadline = time.monotonic() + PARSE_SECONDS
    for attempt in range(2):
        # Transport timeouts cover individual I/O phases. Bound the caller's
        # wall time too, including time waiting for a worker.
        end = min(deadline, time.monotonic() + ATTEMPT_SECONDS)
        future = _workers.submit(_generate, prompt, model, end)
        try:
            return future.result(timeout=max(0, end - time.monotonic()))
        except FutureTimeout:
            future.cancel()
            raise  # A running call may still finish. Never overlap retries.
        except errors.APIError as exc:
            if exc.code not in (408, 500, 502, 503, 504):
                raise
            if attempt or deadline - time.monotonic() < 2:
                raise
        except httpx.TransportError:
            if attempt or deadline - time.monotonic() < 2:
                raise
        time.sleep(0.5)


@lru_cache(maxsize=128)
def _parse(user_input, model):
    prompt = f"""Parse this football scouting request into the supplied schema.
Return only the best role and relevant fields. Omit defaults, nulls and zero
adjustments. Never recommend players or invent stats, constraints or traits.
Examples: Rodri replacement = defensive_midfielder, ball-playing defender =
ball_playing_centre_back, deep-lying playmaker = deep_lying_playmaker, creative #10 = creative_midfielder, fast wide player = winger.
Set preferred_foot only for an explicit Left or Right foot requirement, never
from wing side or reference. Put every unsupported constraint verbatim in
unsupported_requirements, including wing side, league, price or unavailable
stat bounds. Still select the broad role. Do not approximate unsupported filters.
Copy player_reference verbatim, including partial names. Never expand a surname. Use stylistic for like/similar,
replacement for successors, role_search without a reference, auto if unclear.
Use age_preference only for explicit words young/prime/experienced.
Age bounds are inclusive integers. For "under N" subtract one from N:
under 24 -> max_age 23, under 25 -> max_age 24, under 26 -> max_age 25.
"25 or younger" -> max_age 25. "Over 25" -> min_age 26.
Never infer numeric ages. Season labels such as 2025/26
are never ages or thresholds. Extract ALL explicit numeric stat constraints into
statistical_filters, distinguishing season goals, assists and minutes from
per-90 rates (_p90, including xA). At least 8 assists means min_assists=8.
Use min for lower bounds and max for upper bounds. Never infer thresholds.
Adjust mentioned priorities from -0.20 (less) to +0.20 (more). Score requested
or strongly implied traits from 0 to 1. Dribbling means ball_carrying,
passing skill means passing_quality. Defensive recoveries emphasize defending.
Retaining possession under pressure
means press_resistance. Shot stopping, distribution, sweeping and cross claiming
are goalkeeper-only. Never infer traits solely from the reference.
Request: {json.dumps(user_input, ensure_ascii=False)}"""
    return call_gemini(prompt, model)


def parse_scouting_request(user_input):
    model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    parsed = _parse(user_input.strip(), model).model_copy(deep=True)
    return check_requirements(parsed, user_input)


def check_requirements(parsed, user_input):
    # Check common explicit wording independently of model omissions.
    text = re.sub(r"[-‐‑–—]", " ", user_input.lower())
    feet = re.findall(r"\b(left|right)\s*foot(?:ed|er)?\b", text)
    feet += re.findall(r"\b(?:preferred|stronger|dominant) foot\s*(?:is|:|=)?\s*(left|right)\b", text)
    warnings = list(parsed.unsupported_requirements)
    for league in re.findall(r'\b(?:premier league|la liga|ligue 1|bundesliga|serie a)\b', text):
        warnings.append(f'League restriction ({league.title()})')
    if re.search(r"\b(?:not|except|avoid|exclude|excluding|no|not filter by) (?:a )?(?:left|right) ?foot", text):
        parsed.preferred_foot = None
        warnings.append("Negated foot requirement")
    elif re.search(r"\b(?:two footed|both feet|ambidextrous|either foot|(?:left|right) (?:or|and) (?:left|right) foot)", text) or len(set(feet)) > 1:
        parsed.preferred_foot = None
        warnings.append("Combined foot preferences")
    elif feet:
        parsed.preferred_foot = feet[0].title()
        warnings = [w for w in warnings if re.sub(r"[-‐‑–—]", " ", w.lower()) not in
                    {feet[0] + " footed", feet[0] + " foot"}]
    else:
        if re.search(r"\b(?:foot|feet|footer|footed)\b", text):
            warnings.append("Unclear preferred foot")
        parsed.preferred_foot = None
    wing = r"\b(?:left|right)(?: hand| sided)? (?:wing(?:er)?|flank|side|wide|midfield(?:er)?|inside forward)\b"
    if (re.search(wing, text) or re.search(r"\b(?:rw|lw|rm|lm|(?:out wide|wing|winger|play|plays) on the (?:left|right))\b", text)):
        warnings = [w for w in warnings if not re.fullmatch(wing, w.lower().replace("-", " "))]
        warnings.append("Wing side (left/right)")
    parsed.unsupported_requirements = list(dict.fromkeys(warnings))
    return ground(parsed, user_input)


def create_scout_request_from_text(user_input):

    parsed = parse_scouting_request(user_input)

    request = create_request(parsed.role)

    request = apply_parser_output(
        request,
        parsed
    )

    request["explicit_role"] = named_role(user_input) is not None
    return request, parsed


if __name__ == "__main__":

    user_input = (
        "I need a young creative midfielder who can replace Rayan Cherki, "
        "create chances, progress well, and play under pressure."
    )

    request, parsed = create_scout_request_from_text(user_input)

    print("\nPARSED REQUEST:")
    print(parsed.model_dump_json(indent=4))

    print("\nSCOUTIQ REQUEST:")
    print(json.dumps(request, indent=4))

    results = scout_players(
        request,
        number_of_players=10
    )

    print("\nFINAL SCOUTIQ RANKINGS:")
    print(
        results[
            [
                "player",
                "team",
                "league",
                "age",
                "pos",
                "scout_score"
            ]
        ].to_string(index=False)
    )
