"""Read-only evidence for the default scouting dataset. Never used for ranking."""
from functools import lru_cache

import pandas as pd

from scout import (STAT_COLUMN_MAP, WIDE_ROLES, position_pool, _deduplicate_players, df,
                   negative_features, trait_feature_groups)
from similarity import ROLE_CONFIGS
from compatibility import position_evidence

# Representative measures for requested emphasis. These never change weights.
PRIORITY_STATS = {
    'defending': 'ball_recoveries_p90', 'passing': 'ss_accuratePassesPercentage',
    'possession': 'possession_lost_p90', 'progression': 'successful_dribbles_p90',
    'attacking': 'goals_p90', 'creation': 'key_passes_p90',
    'goalkeeping': 'save_pct', 'physical': 'sprints_p90', 'discipline': 'fouls_p90',
}
TRAIT_STATS = {
    'shot_stopping': 'goals_prevented_p90', 'sweeping': 'runs_out_p90',
    'passing_quality': 'ss_accuratePassesPercentage', 'finishing': 'goals_p90',
    'distribution': 'accurate_long_balls_p90',
}
EXTRA_STATS = {'tackles_p90', 'xg_buildup_share', 'np_g_minus_xg_p90',
               'error_lead_to_shot_p90', 'dribbled_past_p90', 'fouled_p90'}
EVIDENCE_FIELDS = set(PRIORITY_STATS.values()) | EXTRA_STATS
for config in ROLE_CONFIGS.values():
    EVIDENCE_FIELDS.update(config['style_features'])
    EVIDENCE_FIELDS.update(config['quality_features'])


@lru_cache(maxsize=5)
def benchmarks(position, wide=False):
    # Same broad, unfiltered position pool as performance. Exclude unavailable
    # observations from descriptive comparisons, even if a scorer imputes them.
    pool = _deduplicate_players(position_pool(df, position, wide))
    data = pool[sorted(EVIDENCE_FIELDS.intersection(pool.columns))]
    return data.median().to_dict(), data.std(ddof=0).to_dict(), len(pool)


def measure(row, key):
    return None if row is None or pd.isna(row.get(key)) else float(row[key])


def requested_stats(request, parsed):
    filters = request.get('statistical_filters', {})
    required = {}
    for stat, columns in STAT_COLUMN_MAP.items():
        bounds = {limit: filters[f'{limit}_{stat}'] for limit in ('min', 'max')
                  if filters.get(f'{limit}_{stat}') is not None}
        if bounds:
            key = next((c for c in columns if c in df), columns[0])
            required[key] = bounds

    def emphasized(weights):
        return [k for k in sorted(weights, key=weights.get, reverse=True) if weights[k] > 0]

    extras = []
    for trait in emphasized(request.get('trait_adjustments', {})):
        if trait in trait_feature_groups:
            extras.append(TRAIT_STATS.get(trait, trait_feature_groups[trait][0]))
    for category in emphasized(parsed.get('priority_adjustments', {})):
        if category in PRIORITY_STATS:
            extras.append(PRIORITY_STATS[category])
    return required, list(dict.fromkeys(extras))


def component_details(trace, idx):
    return {
        'style_similarity' if name == 'style_sim' else name: {
            'weight': weight, 'value': values.at[idx],
            'points': contribution.at[idx] * 100,
            'imputed': bool(pd.isna(original.at[idx])),
        }
        for name, (weight, original, values, contribution) in trace.items()
    }


def explain(rankings, results, trace, request, parsed, reference, fields):
    required, emphasis = requested_stats(request, parsed)
    config = ROLE_CONFIGS[request['role']]
    medians, spread, population_size = benchmarks(request['position'], request['role'] in WIDE_ROLES)

    def available(key, row):
        return (measure(row, key) is not None and pd.notna(spread.get(key))
                and spread[key] > 0)

    style = [key for key in config['style_features'] if available(key, reference)]
    # Keep unusual reference measures in detailed comparisons, off headline cards.
    style.sort(key=lambda k: abs(reference[k] - medians[k]) / spread[k], reverse=True)
    highlights = list(dict.fromkeys(emphasis[:2]))
    quality = config['quality_features']
    for item, idx in zip(rankings, results.index, strict=True):
        row = df.loc[idx]
        parts = component_details(trace, idx)
        adjustment = position_evidence(request['role'], item['search_mode'], row)
        base = sum(part['points'] for part in parts.values())
        adjustment.update(base_points=base, delta_points=base * (adjustment['factor'] - 1))
        for part in parts.values():
            part['points'] *= adjustment['factor']
        item.update(preferred_foot=row.get('fifa_foot'), position_adjustment=adjustment, season=row['season'], minutes=row['minutes'], components=parts,
                    stats={key: measure(row, key) for key in fields})
        item['scores']['trait_fit'] = parts.get('trait_fit', {}).get('value')
        # Use only directional role-quality measures for strengths/weaknesses.
        # Activity volume or a different playing style alone is not a weakness.
        contrasts = {}
        for key in quality:
            if available(key, row):
                direction = -1 if key in negative_features else 1
                contrasts[key] = direction * (row[key] - medians[key]) / spread[key]
        evidence = {}
        for kind, sign in [('strength', 1), ('weakness', -1)]:
            meaningful = [k for k in contrasts if contrasts[k] * sign >= 0.5]
            if meaningful:
                key = max(meaningful, key=lambda k: contrasts[k] * sign * quality[k])
                evidence[kind] = {'key': key, 'median': medians[key]}

        distances = {k: abs(row[k] - reference[k]) / spread[k]
                     for k in style if available(k, row)}
        if distances:
            ordered = sorted(distances, key=distances.get)
            evidence['closest'] = ordered[0]
            if len(ordered) > 1 and distances[ordered[-1]] >= 0.5:
                evidence['difference'] = ordered[-1]
        item['evidence'] = evidence
    eligibility = None
    if request.get('explicit_role'):
        eligibility = {
            'defensive_midfielder': 'Defensive midfield label, or central/uncertain position with at least three median-or-better measures across recoveries, tackles won, interceptions and own-half pass share.',
            'deep_lying_playmaker': 'Central or defensive midfield evidence plus median-or-better passing volume or xG buildup share and own-half pass share or completed long balls. Uncertain positions need three of four. These are proxies for deeper distribution.',
            'goalkeeper': 'Requires a goalkeeper position tag.',
        }.get(request['role'], 'Requires compatible position evidence, or two supporting statistical proxies when labels are missing or contradictory.')
    return {'eligibility': eligibility, 'notice': results.attrs.get('notice'), 'filters': required, 'highlights': highlights, 'emphasis': emphasis,
            'pool_size': len(next(iter(trace.values()))[1]) if trace else 0,
            'includes_wide_midfielders': request['role'] in WIDE_ROLES,
            'population_size': population_size, 'position': request['position']}
