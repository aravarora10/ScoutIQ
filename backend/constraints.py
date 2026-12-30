"""Ground hard constraints in the request, independently of generated numbers."""
import math
import re
from names import supplied_name


class ConstraintError(ValueError):
    pass


ROLES = {
    'deep_lying_playmaker': r'deep lying playmakers?|dlp',
    'defensive_midfielder': r'(?:defensive|holding) (?:central )?midfielders?|cdm|dm',
    'box_to_box_midfielder': r'box to box(?: midfielders?)?',
    'creative_midfielder': r'(?:creative|attacking) midfielders?|cam',
    'ball_playing_centre_back': r'ball playing (?:cent(?:re|er) backs?|cb)',
    'centre_back': r'cent(?:re|er) ?backs?|central defenders?|cb',
    'fullback': r'(?:full|left|right|wing) ?backs?|lb|rb',
    'goalkeeper': r'goalkeepers?|keepers?|gk',
    'winger': r'wingers?|(?:left|right) wing|rw|lw',
    'inside_forward': r'inside forwards?',
    'striker': r'strikers?|cent(?:re|er) forwards?|st',
}


def named_role(text):
    text = re.sub(r'[-‐‑–—\s]+', ' ', text.lower())
    found = set()
    for role, pattern in ROLES.items():
        pattern = rf'\b(?:{pattern})\b'
        if re.search(pattern, text):
            if re.search(r'\b(?:not|avoid|except|excluding|no) (?:a |an )?' + pattern, text):
                raise ConstraintError('Please specify one positive role rather than an exclusion.')
            found.add(role)
            text = re.sub(pattern, ' ', text)
    if len(found) > 1:
        raise ConstraintError('Please search for one tactical role at a time.')
    return next(iter(found), None)


STAT = (r'expected assists?|xa|key passes|successful dribbles?|aerial duels won|'
        r'interceptions?|tackles?|goals?|assists?|minutes?|mins?|age|years? old')
OP = (r'no more than|no less than|at least|at most|minimum(?: of)?|maximum(?: of)?|'
      r'min|max|under|below|younger than|over|above|older than|more than|less than|'
      r'fewer than|exactly|>=|<=|≤|≥|<|>|=')
RATE = r'(?:\s*(?:per\s*|/|p)90(?:\s*minutes?)?)'
FIELDS = {'goal': 'goals', 'assist': 'assists', 'minute': 'minutes', 'min': 'minutes',
          'key passes': 'key_passes', 'expected assist': 'xa', 'xa': 'xa',
          'successful dribble': 'successful_dribbles', 'tackle': 'tackles',
          'interception': 'interceptions', 'aerial duels won': 'aerial_duels_won',
          'year old': 'age', 'years old': 'age', 'age': 'age'}


def bounds(text, fields):
    text = re.sub(r'\b(?:premier league|la liga|ligue 1|bundesliga|serie a)\b', ' ', text)
    text = re.sub(r'\b(\d+)\s*(?:or|and) (younger|older)\b', r'\1 or \2', text)
    text = re.sub(r'\b(\d+)\s+(goals?|assists?|minutes?)\s+or\s+(more|less|fewer)\b',
                  lambda m: ('at least ' if m[3] == 'more' else 'at most ') + m[1] + ' ' + m[2], text)
    text = re.sub(r'\bper[- ]90\b', 'per 90', text)
    text = re.sub(r'\bunder[- ]', 'under ', text)
    text = re.sub(r'\b(?:no age limit|any age|all ages)\b', ' ', text)
    text = re.sub(r'\b(\d+)\s*(?:or|and) (more|fewer|less)\s+(?=goals?|assists?|minutes?)',
                  lambda m: ('at least ' if m[2] == 'more' else 'at most ') + m[1] + ' ', text)
    words = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
    text = re.sub(r'\b(' + '|'.join(words) + r') (?=(?:' + STAT + r')\b)',
                  lambda m: str(words.index(m[1])) + ' ', text)
    if re.search(r'\b(?:at least|at most|under(?! pressure)|over|younger than|older than|exactly)\s+(?![\d.])\S', text):
        raise ConstraintError('Please use digits for numeric limits.')
    if re.search(r'(?:^|\s)-\d|\d+\s*(?:goals?|assists?|minutes?)\s+or\b|\b\d+\s+(?:goals?|assists?)\s+and\s+(?:goals?|assists?)\b', text):
        raise ConstraintError('Please specify separate positive limits for each statistic.')
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text.lower())
    text = re.sub(r'\b(?:2025/26|25/26)\b|#(?:6|8|9|10)\b', ' ', text)
    text = re.sub(r'\bseason 2526\b', ' ', text)
    text = re.sub(r'\bu-?(?=\d)', 'under ', text)
    text = re.sub(r'(\d+)[- ](?:year|years)[- ]old', r'\1 years old', text)
    text = re.sub(r'\b(?:aged?|ages) (?:between )?(\d+)\s*(?:-|to|and)\s*(\d+)',
                  r'age >= \1 and age <= \2', text)
    result = {}
    for number in re.finditer(r'(?<![\w.])(?:\d+(?:\.\d+)?|\.\d+)', text):
        left, right = text[:number.start()], text[number.end():]
        value = float(number.group())
        if not math.isfinite(value):
            raise ConstraintError('Please check the numeric limit.')
        if value == 90 and re.search(r'(?:per\s*|/)$', left):
            continue
        prefix = re.search(rf'(?<!\w)({OP})\s*$', left)
        op = prefix[1] if prefix else ''
        before = left[:prefix.start()] if prefix else left
        after = re.match(rf'\s*(\+)?\s*({STAT})\b({RATE})?', right)
        prior = re.search(rf'\b({STAT})\b({RATE})?\s*[:=]?\s*$', before)
        suffix = re.match(r'\s*(?:or )?(younger|older|less|more)\b', right)
        if re.search(r'\b(?:not|avoid|except|excluding|without)\s*$', before):
            raise ConstraintError('Please express numeric requirements as positive minimums or maximums.')
        if after and re.match(r'\s*(?:per|/)\s*(?:game|match|start|minute)\b', right[after.end():]):
            raise ConstraintError('Please specify season totals or supported per-90 rates.')
        if after:
            unit, rate = after[2], after[3]
            if after[1]:
                op = '>='
        elif prior and (op or prior[1] == 'age'):
            unit, rate = prior[1], prior[2]
        elif suffix or re.search(r'\baged\s*$', before) or op in (
                'under', 'over', 'younger than', 'older than', 'below', 'above'):
            unit, rate = 'age', None
            if suffix:
                op = '<=' if suffix[1] in ('younger', 'less') else '>='
        else:
            raise ConstraintError(f'Cannot verify the requirement around {number.group()}. Specify age or a supported statistic and unit.')
        key = FIELDS[unit if unit in FIELDS else unit.removesuffix('s')] + ('_p90' if rate else '')
        integer = key in ('age', 'goals', 'assists', 'minutes')
        if key != 'age' and 'min_' + key not in fields:
            raise ConstraintError(f'Unsupported unit for {unit}. Use season totals for assists and minutes, or per 90 for rate statistics.')
        if integer and not value.is_integer():
            raise ConstraintError(f'Use a whole number for {key}.')
        if key == 'age' and not 16 <= value <= 40:
            raise ConstraintError('Specify an age between 16 and 40.')
        strict = op in ('under', 'below', 'younger than', '<', 'less than', 'fewer than',
                        'over', 'above', 'older than', '>', 'more than')
        if strict and not integer:
            raise ConstraintError('Use “at least” or “at most” for per-90 thresholds.')
        upper = op in ('under', 'below', 'younger than', '<', 'less than', 'fewer than',
                       'at most', 'no more than', 'maximum', 'maximum of', 'max', '<=', '≤')
        exact = op in ('exactly', '=') or (key == 'age' and not op)
        if strict:
            value += -1 if upper else 1
        if integer:
            value = int(value)
        for side in (['min', 'max'] if exact else ['max' if upper else 'min']):
            name = side + '_' + key
            result[name] = (max if side == 'min' else min)(value, result.get(name, value))
        if key == 'minutes' and result.get('max_minutes', 630) < 630:
            raise ConstraintError('Players need at least 630 minutes. Please revise the maximum.')
        if result.get('min_' + key, 0) > result.get('max_' + key, float('inf')):
            raise ConstraintError(f"Conflicting limits for {key.replace('_', ' ')}. Please revise the range.")
    return result


def ground(parsed, text):
    parsed.role = named_role(text) or parsed.role
    if parsed.player_reference:
        parsed.player_reference = supplied_name(text, parsed.player_reference)
        if not parsed.player_reference:
            parsed.search_mode = 'role_search'
    text = text.lower()
    intent = re.sub(r"\b(?:would|i’d|i'd) like\b", '', text)
    if re.search(r'\b(?:like|similar to|replacement for|replace)\b', intent) and not parsed.player_reference:
        raise ConstraintError('Please provide the reference player’s full name.')
    if parsed.player_reference and re.search(r'\b(?:like|similar to)\b', intent) and not re.search(r'\breplace(?:ment)?\b', text):
        parsed.search_mode = 'stylistic'
    schema = type(parsed.statistical_filters)
    limits = bounds(text, schema.model_fields)
    parsed.min_age = limits.pop('min_age', None)
    parsed.max_age = limits.pop('max_age', None)
    parsed.statistical_filters = schema(**limits)
    if re.search(r'\b(?:not|no|avoid|except)\s+(?:young|prime|experienced)\b', text):
        raise ConstraintError('Please specify an age range instead of a negative age preference.')
    age_text = text.replace((parsed.player_reference or '').lower(), ' ') if parsed.player_reference else text
    words = set(re.findall(r'\b(?:young|prime|experienced)\b', age_text))
    if len(words) > 1:
        raise ConstraintError('Use a numeric age range to clarify the age preference.')
    parsed.age_preference = 'any'
    if parsed.min_age is None and parsed.max_age is None and words:
        parsed.age_preference = words.pop()
    return parsed
