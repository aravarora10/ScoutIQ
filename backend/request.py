# ============================================================
# SCOUTIQ STRUCTURED REQUEST
# ============================================================


# ------------------------------------------------------------
# ROLE PROFILES
# ------------------------------------------------------------

role_profiles = {

    "goalkeeper": {
        "position": "GK",
        "max_age": None,
    },

    "centre_back": {
        "position": "DF",
        "max_age": None,
    },

    "ball_playing_centre_back": {
        "position": "DF",
        "max_age": None,
    },

    "fullback": {
        "position": "DF",
        "max_age": None,
    },

    "defensive_midfielder": {
        "position": "MF",
        "max_age": None,
    },

    "box_to_box_midfielder": {
        "position": "MF",
        "max_age": None,
    },

    "deep_lying_playmaker": {"position": "MF", "max_age": None},

    "creative_midfielder": {
        "position": "MF",
        "max_age": None,
    },

    "winger": {
        "position": "FW",
        "max_age": None,
    },

    "inside_forward": {
        "position": "FW",
        "max_age": None,
    },

    "striker": {
        "position": "FW",
        "max_age": None,
    },
}


# ------------------------------------------------------------
# DEFAULT PRIORITIES
# ------------------------------------------------------------

default_priorities = {

    "defensive_midfielder": {
        "defending": 0.85,
        "passing": 0.35,
        "possession": 0.90,
        "progression": 0.10,
        "creation": 0.15,
        "attacking": 0.10,
    },

    "box_to_box_midfielder": {
        "defending": 0.50,
        "passing": 0.45,
        "possession": 0.45,
        "progression": 0.60,
        "creation": 0.40,
        "attacking": 0.20,
    },

    "deep_lying_playmaker": {
        "passing": .95, "possession": .75, "progression": .55,
        "creation": .35, "defending": .35, "attacking": .05,
    },

    "creative_midfielder": {
        "defending": 0.15,
        "passing": 0.80,
        "possession": 0.25,
        "progression": 0.90,
        "creation": 0.95,
        "attacking": 0.70,
    },

    "centre_back": {
        "defending": 0.90,
        "passing": 0.20,
        "progression": 0.10,
        "possession": 0.40,
        "creation": 0.05,
    },

    "ball_playing_centre_back": {
        "defending": 0.85,
        "passing": 0.30,
        "progression": 0.20,
        "possession": 0.75,
    },

    "fullback": {
        "defending": 0.70,
        "passing": 0.40,
        "progression": 0.30,
        "possession": 0.50,
        "creation": 0.10,
        "attacking": 0.05,
    },

    "winger": {
        "progression": 0.90,
        "possession": 0.40,
        "creation": 0.85,
        "attacking": 0.95,
    },

    "inside_forward": {
        "progression": 0.70,
        "possession": 0.25,
        "creation": 0.90,
        "attacking": 0.75,
    },

    "striker": {
        "progression": 0.40,
        "possession": 0.35,
        "creation": 0.25,
        "attacking": 0.90,
    },

    "goalkeeper": {
        "goalkeeping": 0.40,
        "passing": 0.20,
        "possession": 0.10,
        "progression": 0.05,
    },
}


# ------------------------------------------------------------
# CREATE BASE REQUEST
# ------------------------------------------------------------

def create_request(role):

    if role not in role_profiles:
        raise ValueError(f"Unknown role: {role}")

    return {
        "role": role,

        "position": role_profiles[role]["position"],

        "age": {
            "min": None,
            "max": role_profiles[role]["max_age"],
        },

        "priorities": default_priorities[role].copy(),

        "statistical_filters": {},

        "search_mode": "auto",
    }


# ------------------------------------------------------------
# AGE MODIFIERS
# ------------------------------------------------------------

def apply_age_modifier(request, age_type):

    if age_type == "young":

        request["age"]["min"] = None
        request["age"]["max"] = 25

    elif age_type == "very_young":

        request["age"]["min"] = None
        request["age"]["max"] = 21

    elif age_type == "experienced":

        request["age"]["min"] = 27
        request["age"]["max"] = None

    elif age_type == "veteran":

        request["age"]["min"] = 30
        request["age"]["max"] = None

    elif age_type == "prime":

        request["age"]["min"] = 25
        request["age"]["max"] = 29

    return request


# ------------------------------------------------------------
# PRIORITY MODIFIERS
# ------------------------------------------------------------

def increase_priority(request, category, amount=0.10):

    if category in request["priorities"]:
        request["priorities"][category] += amount


def decrease_priority(request, category, amount=0.10):

    if category in request["priorities"]:
        request["priorities"][category] = max(
            0,
            request["priorities"][category] - amount
        )


# ------------------------------------------------------------
# NORMALIZE PRIORITIES
# ------------------------------------------------------------

def normalize_priorities(request):

    priorities = request["priorities"]

    total = sum(priorities.values())

    if total == 0:
        return request

    for category in priorities:
        priorities[category] /= total

    return request


# ------------------------------------------------------------
# APPLY PARSER OUTPUT
# ------------------------------------------------------------

def apply_parser_output(request, parsed):
    """
    Apply Gemini's adjustments to the base ScoutIQ request.
    """

    # Apply general age preference first
    if hasattr(parsed, "age_preference") and parsed.age_preference and parsed.age_preference != "any":
        request = apply_age_modifier(request, parsed.age_preference)

    # Apply explicit age limits (overrides general preference)
    if parsed.min_age is not None:
        request["age"]["min"] = parsed.min_age

    if parsed.max_age is not None:
        request["age"]["max"] = parsed.max_age

    # Apply Gemini's priority adjustments
    adjustments = parsed.priority_adjustments.model_dump()

    for category, adjustment in adjustments.items():

        if category in request["priorities"]:
            request["priorities"][category] += adjustment

            # Prevent negative priorities
            request["priorities"][category] = max(
                0,
                request["priorities"][category]
            )
    

    # Normalize after applying adjustments
    request = normalize_priorities(request)

    request["player_reference"] = parsed.player_reference
    request["preferred_foot"] = parsed.preferred_foot

    parsed_mode = getattr(parsed, "search_mode", None)
    if parsed_mode is not None:
        request["search_mode"] = parsed_mode

     # Apply Gemini's trait adjustments
    request["trait_adjustments"] = (
        parsed.trait_adjustments.model_dump()
    )

    # Apply Gemini's statistical filters
    stat_filters = getattr(parsed, "statistical_filters", None)
    if stat_filters is None and isinstance(parsed, dict):
        stat_filters = parsed.get("statistical_filters")

    if stat_filters is not None:
        if hasattr(stat_filters, "model_dump"):
            request["statistical_filters"] = {
                k: v for k, v in stat_filters.model_dump().items() if v is not None
            }
        elif isinstance(stat_filters, dict):
            request["statistical_filters"] = {
                k: v for k, v in stat_filters.items() if v is not None
            }
    else:
        request.setdefault("statistical_filters", {})

    return request


# ------------------------------------------------------------
# TEST
# ------------------------------------------------------------

if __name__ == "__main__":

    request = create_request("defensive_midfielder")

    apply_age_modifier(
        request,
        "experienced"
    )

    increase_priority(
        request,
        "passing",
        0.15
    )

    increase_priority(
        request,
        "progression",
        0.10
    )

    decrease_priority(
        request,
        "attacking",
        0.05
    )

    normalize_priorities(request)

    print("\nScoutIQ structured request:\n")
    print(request)
