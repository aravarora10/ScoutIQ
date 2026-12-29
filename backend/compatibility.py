"""Supplementary FIFA position evidence. Never controls eligibility."""
from functools import lru_cache

FAMILIES = {
    'GK': 'GK', 'CB': 'CB LCB RCB', 'FB': 'LB RB LWB RWB',
    'DM': 'CDM LDM RDM', 'CM': 'CM LCM RCM', 'AM': 'CAM LAM RAM',
    'WM': 'LM RM', 'W': 'LW RW', 'ST': 'ST LS RS', 'CF': 'CF',
}
FAMILY = {code: group for group, codes in FAMILIES.items() for code in codes.split()}

# Direct, compatible, adjacent. Other usable outfield positions are mismatches.
TIERS = {
    'goalkeeper': ('GK', '', ''),
    'centre_back': ('CB', '', 'DM FB'),
    'ball_playing_centre_back': ('CB', 'DM', 'FB'),
    'fullback': ('FB', 'WM', 'CB W'),
    'defensive_midfielder': ('DM', 'CM', 'CB FB AM'),
    'box_to_box_midfielder': ('CM', 'DM AM', 'WM FB'),
    'creative_midfielder': ('AM', 'CM WM', 'DM W CF'),
    'winger': ('W', 'WM', 'AM CF ST'),
    'inside_forward': ('W CF', 'WM ST', 'AM'),
    'striker': ('ST', 'CF', ''),
}


def compatibility(role, mode, position, best, club):
    best = str(best).strip().upper()
    club = str(club).strip().upper()
    return _compatibility(role, mode, position, best if best in FAMILY else None,
                          club if club in FAMILY else None)


@lru_cache(maxsize=4096)
def _compatibility(role, mode, position, best, club):
    """Use the most compatible credible label, ignoring SUB, RES and unknowns."""
    if mode == 'stylistic':
        return 'style_only', 1.0, best, club
    groups = {FAMILY[c] for c in (best, club) if c in FAMILY}
    if not groups or role not in TIERS:
        return 'unknown', 1.0, best, club
    # Goalkeeper/outfield conflicts and implausible opposite-end labels
    # are unreliable. Ordinary differences can describe versatility.
    if (('GK' in groups and (position != 'GK' or len(groups) > 1))
            or (position == 'GK' and groups != {'GK'})
            or (groups <= {'CB', 'FB'} and position == 'FW')
            or (groups <= {'ST', 'CF', 'W'} and position == 'DF')
            or (groups & {'CB', 'FB'} and groups & {'ST', 'CF'})):
        return 'conflict', 1.0, best, club
    for labels, tier in zip(TIERS[role], [('direct', 1.0), ('compatible', .97), ('adjacent', .92)]):
        if groups.intersection(labels.split()):
            return tier[0], tier[1], best, club
    return 'mismatch', .82 if role == 'striker' else .85, best, club


def position_evidence(role, mode, row):
    tier, factor, best, club = compatibility(role, mode, row.get('pos'),
                                             row.get('fifa_best_position'), row.get('fifa_club_position'))
    return {'best': best, 'club': club, 'tier': tier, 'factor': factor}
