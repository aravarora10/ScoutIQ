import { Crest, Flag, photoFor } from './PlayerAssets'
import { ChevronDown, ArrowUpRight } from 'lucide-react'
import { PlayerAvatar } from './PlayerAvatar'
import { formatSeason, formatStat, statDefinition, leagueLabel, positionLabel } from '../roleStats'
import { cardKeys, StatGrid } from './Recommendation'
import type { Explanation, PlayerDetail, ReferencePlayerSummary } from '../types'

interface ReferencePlayerCardProps {
  reference: ReferencePlayerSummary
  detail?: PlayerDetail
  context?: Explanation
  role: string
  latestSeason?: number | null
  onClick?: () => void
}

export function ReferencePlayerCard({
  reference,
  detail,
  role,
  context,
  latestSeason,
  onClick,
}: ReferencePlayerCardProps) {
  const season = reference.season ?? detail?.season
  const keys = cardKeys(role, context)
  const stats = reference.stats ?? detail?.stats
  const key = keys.find(k => stats?.[k] != null)
  const stat = key && statDefinition(key)
  return <details className="reference">
    <summary>
      <PlayerAvatar name={reference.player} pos={reference.pos} photo={photoFor(reference)} size="sm" />
      <span className="ref-name"><small>Reference player</small>
        <strong><Flag nation={reference.nation}/>{reference.player}</strong></span>
      <span className="ref-team"><Crest team={reference.team} />{reference.team} · {leagueLabel(reference.league)}</span>
      <span className="ref-pos">{positionLabel(reference.pos)}</span>
      {key && stat && <span className="ref-stat">{stat.label} <strong>{formatStat(stats?.[key], stat.format)}</strong></span>}
      <span>{season && latestSeason && season !== latestSeason ? 'Historical · ' : ''}{formatSeason(season)}</span>
      <ChevronDown size={18}/>
    </summary>
    <div className="ref-body">
      <p>{reference.team} · {leagueLabel(reference.league)} · {positionLabel(reference.pos)} · Age {reference.age ?? '—'}{!keys.includes('minutes') && ` · ${reference.minutes?.toLocaleString() ?? '—'} min`}</p>
      <StatGrid keys={keys} stats={stats}/>
      <button onClick={onClick}>Reference profile <ArrowUpRight size={16}/></button>
    </div>
  </details>
}
