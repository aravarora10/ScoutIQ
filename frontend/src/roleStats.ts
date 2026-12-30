export interface StatDefinition {
  key: string
  label: string
  format: 'per90' | 'ratioPct' | 'rawPct' | 'int' | 'rating' | 'speed'
}

export const ROLE_PRIMARY_STATS: Record<string, [StatDefinition, StatDefinition]> = {
  goalkeeper: [
    { key: 'save_pct', label: 'Save %', format: 'ratioPct' },
    { key: 'goals_prevented_p90', label: 'Goals Prev /90', format: 'per90' },
  ],
  centre_back: [
    { key: 'ss_aerialDuelsWonPercentage', label: 'Aerial Won', format: 'rawPct' },
    { key: 'clearances_p90', label: 'Clearances /90', format: 'per90' },
  ],
  ball_playing_centre_back: [
    { key: 'ss_accuratePassesPercentage', label: 'Pass Acc', format: 'rawPct' },
    { key: 'accurate_passes_p90', label: 'Acc Passes /90', format: 'per90' },
  ],
  fullback: [
    { key: 'tackles_won_p90', label: 'Tackles Won /90', format: 'per90' },
    { key: 'accurate_crosses_p90', label: 'Crosses /90', format: 'per90' },
  ],
  defensive_midfielder: [
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Acc', format: 'rawPct' },
  ],
  box_to_box_midfielder: [
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
    { key: 'xg_chain_p90', label: 'xG Chain /90', format: 'per90' },
  ],
  deep_lying_playmaker: [
    { key: 'accurate_passes_p90', label: 'Passes completed /90', format: 'per90' },
    { key: 'accurate_long_balls_p90', label: 'Long balls completed /90', format: 'per90' },
  ],
  creative_midfielder: [
    { key: 'key_passes_p90', label: 'Key Passes /90', format: 'per90' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
  ],
  winger: [
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
  ],
  inside_forward: [
    { key: 'goals_p90', label: 'Goals /90', format: 'per90' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
  ],
  striker: [
    { key: 'goals_p90', label: 'Goals /90', format: 'per90' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
  ],
}

export const ROLE_DETAIL_STATS: Record<string, StatDefinition[]> = {
  goalkeeper: [
    { key: 'save_pct', label: 'Save %', format: 'ratioPct' },
    { key: 'inside_box_save_pct', label: 'Inside-Box Save %', format: 'ratioPct' },
    { key: 'goals_prevented_p90', label: 'Goals Prevented /90', format: 'per90' },
    { key: 'saves_p90', label: 'Saves /90 (Volume)', format: 'per90' },
    { key: 'claim_success_pct', label: 'Claim Success %', format: 'ratioPct' },
    { key: 'sweep_success_pct', label: 'Sweep Success %', format: 'ratioPct' },
    { key: 'ss_accurateLongBallsPercentage', label: 'Long Ball Acc', format: 'rawPct' },
    { key: 'high_claims_p90', label: 'High Claims /90', format: 'per90' },
  ],
  centre_back: [
    { key: 'clearances_p90', label: 'Clearances /90', format: 'per90' },
    { key: 'ss_aerialDuelsWonPercentage', label: 'Aerial Duels Won', format: 'rawPct' },
    { key: 'ss_groundDuelsWonPercentage', label: 'Ground Duels Won', format: 'rawPct' },
    { key: 'tackles_won_p90', label: 'Tackles Won /90', format: 'per90' },
    { key: 'interceptions_p90', label: 'Interceptions /90', format: 'per90' },
    { key: 'blocked_shots_p90', label: 'Blocked Shots /90', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Accuracy', format: 'rawPct' },
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
  ],
  ball_playing_centre_back: [
    { key: 'accurate_passes_p90', label: 'Accurate Passes /90', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Accuracy', format: 'rawPct' },
    { key: 'ss_accurateLongBallsPercentage', label: 'Long Ball Acc', format: 'rawPct' },
    { key: 'opp_half_pass_share', label: 'Opp-Half Pass Share', format: 'ratioPct' },
    { key: 'clearances_p90', label: 'Clearances /90', format: 'per90' },
    { key: 'ss_aerialDuelsWonPercentage', label: 'Aerial Duels Won', format: 'rawPct' },
    { key: 'interceptions_p90', label: 'Interceptions /90', format: 'per90' },
    { key: 'xg_buildup_p90', label: 'xG Buildup /90', format: 'per90' },
  ],
  fullback: [
    { key: 'tackles_won_p90', label: 'Tackles Won /90', format: 'per90' },
    { key: 'interceptions_p90', label: 'Interceptions /90', format: 'per90' },
    { key: 'accurate_crosses_p90', label: 'Accurate Crosses /90', format: 'per90' },
    { key: 'ss_accurateCrossesPercentage', label: 'Cross Accuracy', format: 'rawPct' },
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'key_passes_p90', label: 'Key Passes /90', format: 'per90' },
    { key: 'ss_groundDuelsWonPercentage', label: 'Ground Duels Won', format: 'rawPct' },
    { key: 'sprints_p90', label: 'Sprints /90', format: 'per90' },
  ],
  defensive_midfielder: [
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
    { key: 'tackles_won_p90', label: 'Tackles Won /90', format: 'per90' },
    { key: 'interceptions_p90', label: 'Interceptions /90', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Accuracy', format: 'rawPct' },
    { key: 'accurate_passes_p90', label: 'Accurate Passes /90', format: 'per90' },
    { key: 'ss_groundDuelsWonPercentage', label: 'Ground Duels Won', format: 'rawPct' },
    { key: 'dispossessed_p90', label: 'Dispossessed /90', format: 'per90' },
    { key: 'xg_buildup_p90', label: 'xG Buildup /90', format: 'per90' },
  ],
  box_to_box_midfielder: [
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
    { key: 'tackles_won_p90', label: 'Tackles Won /90', format: 'per90' },
    { key: 'xg_chain_p90', label: 'xG Chain /90', format: 'per90' },
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'distance_p90', label: 'Distance (km/90)', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Accuracy', format: 'rawPct' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
  ],
  deep_lying_playmaker: [
    { key: 'accurate_passes_p90', label: 'Passes completed /90', format: 'per90' },
    { key: 'accurate_long_balls_p90', label: 'Long balls completed /90', format: 'per90' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass accuracy', format: 'rawPct' },
    { key: 'own_half_pass_share', label: 'Own-half pass share', format: 'ratioPct' },
    { key: 'accurate_final_third_passes_p90', label: 'Final-third passes completed /90', format: 'per90' },
    { key: 'ball_recoveries_p90', label: 'Recoveries /90', format: 'per90' },
    { key: 'key_passes_p90', label: 'Key passes /90', format: 'per90' },
  ],
  creative_midfielder: [
    { key: 'key_passes_p90', label: 'Key Passes /90', format: 'per90' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
    { key: 'ss_assists', label: 'Assists (Season)', format: 'int' },
    { key: 'big_chances_created_p90', label: 'Big Chances /90', format: 'per90' },
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'final_third_pass_share', label: 'Final-3rd Pass Share', format: 'ratioPct' },
    { key: 'ss_accuratePassesPercentage', label: 'Pass Accuracy', format: 'rawPct' },
    { key: 'xg_chain_p90', label: 'xG Chain /90', format: 'per90' },
  ],
  winger: [
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'ss_successfulDribblesPercentage', label: 'Dribble Success', format: 'rawPct' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
    { key: 'key_passes_p90', label: 'Key Passes /90', format: 'per90' },
    { key: 'accurate_crosses_p90', label: 'Accurate Crosses /90', format: 'per90' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
    { key: 'ss_goals', label: 'Goals (Season)', format: 'int' },
    { key: 'ss_assists', label: 'Assists (Season)', format: 'int' },
  ],
  inside_forward: [
    { key: 'ss_goals', label: 'Goals (Season)', format: 'int' },
    { key: 'goals_p90', label: 'Goals /90', format: 'per90' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
    { key: 'shots_p90', label: 'Shots /90', format: 'per90' },
    { key: 'inside_box_shot_share', label: 'Inside-Box Shots', format: 'ratioPct' },
    { key: 'successful_dribbles_p90', label: 'Dribbles /90', format: 'per90' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
    { key: 'ss_assists', label: 'Assists (Season)', format: 'int' },
  ],
  striker: [
    { key: 'ss_goals', label: 'Goals (Season)', format: 'int' },
    { key: 'goals_p90', label: 'Goals /90', format: 'per90' },
    { key: 'np_xg_p90', label: 'np-xG /90', format: 'per90' },
    { key: 'shots_on_target_p90', label: 'Shots on Target /90', format: 'per90' },
    { key: 'inside_box_shot_share', label: 'Inside-Box Shots', format: 'ratioPct' },
    { key: 'ss_aerialDuelsWonPercentage', label: 'Aerial Duels Won', format: 'rawPct' },
    { key: 'ss_assists', label: 'Assists (Season)', format: 'int' },
    { key: 'xa_p90', label: 'xA /90', format: 'per90' },
  ],
}

export function getPrimaryStats(role: string): [StatDefinition, StatDefinition] {
  return (
    ROLE_PRIMARY_STATS[role] ?? [
      { key: 'goals_p90', label: 'Goals /90', format: 'per90' },
      { key: 'xa_p90', label: 'xA /90', format: 'per90' },
    ]
  )
}

export function getDetailStats(role: string): StatDefinition[] {
  return ROLE_DETAIL_STATS[role] ?? ROLE_DETAIL_STATS.creative_midfielder
}

export function formatStat(value: number | null | undefined, format: StatDefinition['format']): string {
  if (value === null || value === undefined || Number.isNaN(value) || !Number.isFinite(value)) {
    return '—'
  }
  switch (format) {
    case 'ratioPct':
      return `${(value * 100).toFixed(1)}%`
    case 'rawPct':
      return `${value.toFixed(1)}%`
    case 'int':
      return Math.round(value).toLocaleString('en-US')
    case 'rating':
      return value.toFixed(2)
    case 'speed':
      return `${value.toFixed(1)} km/h`
    case 'per90':
    default:
      return value.toFixed(2)
  }
}

export function formatSeason(season: number | null | undefined): string {
  if (season === null || season === undefined) return 'Unknown season'
  const str = String(season)
  if (str.length === 4) {
    return `20${str.slice(0, 2)}/${str.slice(2, 4)}`
  }
  return str
}

export function formatRoleLabel(role: string): string {
  return role
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

export function formatScore(score: number | null | undefined): string {
  if (score === null || score === undefined || Number.isNaN(score) || !Number.isFinite(score)) {
    return '—'
  }
  return `${Math.round(score * 100)}`
}

export function formatSearchMode(mode: string): string {
  switch (mode) {
    case 'stylistic':
      return 'Stylistic Match'
    case 'replacement':
      return 'Direct Replacement'
    case 'role_search':
    default:
      return 'Role Search'
  }
}

const positions: Record<string, string> = {
  GK: 'Goalkeeper', DF: 'Defender', MF: 'Midfielder', FW: 'Forward',
}
export function positionLabel(tags: string) {
  return tags.split(',').map(t => positions[t.trim()] ?? 'Unlisted').join(' / ')
}

export function leagueLabel(league: string) {
  return league.replace(/^(ENG|FRA|ESP|GER|ITA)-/, '') || 'League unavailable'
}

const definitions = new Map(Object.values(ROLE_DETAIL_STATS).flat().map(s => [s.key, s]))
const labels: Record<string, string> = {
  ss_assists: 'Assists · season', ss_goals: 'Goals · season', minutes: 'Minutes · season',
  assists_p90: 'Assists /90', goals_p90: 'Goals /90', key_passes_p90: 'Key passes /90',
  xa_p90: 'xA /90', successful_dribbles_p90: 'Dribbles completed /90',
  tackles_p90: 'Tackles /90', tackles_won_p90: 'Tackles won /90',
  aerial_duels_won_p90: 'Aerial duels won /90', ground_duels_won_p90: 'Ground duels won /90',
  interceptions_p90: 'Interceptions /90', big_chances_created_p90: 'Big chances created /90',
  accurate_chipped_passes_p90: 'Accurate chips /90', dribble_attempts_p90: 'Dribble attempts /90',
  possession_lost_p90: 'Possessions lost /90', dispossessed_p90: 'Dispossessions /90',
  dribbled_past_p90: 'Times dribbled past /90', error_lead_to_shot_p90: 'Errors leading to shots /90',
  np_g_minus_xg_p90: 'Non-penalty goals − xG /90',
  accurate_long_balls_p90: 'Completed long balls /90', goal_kicks_p90: 'Goal kicks /90',
  runs_out_p90: 'Keeper runs out /90', touches_p90: 'Touches /90', fouled_p90: 'Fouls drawn /90',
  fouls_p90: 'Fouls committed /90', final_third_pass_share: 'Final-third pass share',
  opp_half_pass_share: 'Passes in opposition half (%)', own_half_pass_share: 'Passes in own half (%)',
  long_ball_share: 'Long ball share', cross_share: 'Cross share', parry_share: 'Parry share',
  inside_box_shot_share: 'Shots in box (%)', xg_buildup_share: 'xG buildup share',
  save_pct: 'Save rate', claim_success_pct: 'Claim success', sweep_success_pct: 'Sweep success',
  goals_prevented_p90: 'Goals prevented /90', ss_tacklesWonPercentage: 'Tackle success',
  ss_aerialDuelsWonPercentage: 'Aerial duel success', ss_groundDuelsWonPercentage: 'Ground duel success',
  ss_successfulDribblesPercentage: 'Dribble success', ss_accuratePassesPercentage: 'Pass accuracy',
  ss_accurateLongBallsPercentage: 'Long ball accuracy', ss_accurateCrossesPercentage: 'Cross accuracy',
}

export function statDefinition(key: string): StatDefinition {
  const known = definitions.get(key)
  const format = key === 'minutes' ? 'int' : key.endsWith('_share') ? 'ratioPct'
    : key.endsWith('Percentage') ? 'rawPct' : known?.format ?? 'per90'
  return { key, label: labels[key] ?? known?.label ?? key.replace(/_p90$/, ' /90').replaceAll('_', ' '), format }
}
