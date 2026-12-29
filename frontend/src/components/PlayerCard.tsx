import { Crest, Flag, photoFor } from './PlayerAssets'
import { ArrowUpRight } from 'lucide-react'
import { PlayerAvatar } from './PlayerAvatar'
import { formatScore, formatSeason, leagueLabel, positionLabel } from '../roleStats'
import { cardKeys, Evidence, RankingReason, StatGrid } from './Recommendation'
import type { Explanation, PlayerDetail, RankedPlayer } from '../types'

interface PlayerCardProps {
  player: RankedPlayer
  rank: number
  role: string
  detail?: PlayerDetail
  context?: Explanation
  onClick: () => void
}

export function PlayerCard({
  player,
  rank,
  role,
  detail,
  context,
  onClick,
}: PlayerCardProps) {
  const season = player.season ?? detail?.season
  const minutes = player.minutes ?? detail?.minutes

  const keys = cardKeys(role, context)
  const count = Math.max(3, Object.keys(context?.filters ?? {}).length)
  return (
    <button className="player" onClick={onClick} aria-label={`View profile for ${player.player}, rank ${rank}`}>
      <div className="identity">
        <PlayerAvatar photo={photoFor(player)} name={player.player} pos={player.pos} />
        <div className="bio">
          <div className="rank">#{String(rank).padStart(2,'0')} <Flag nation={player.nation}/></div>
          <h2>{player.player}</h2>
          <p><Crest team={player.team}/>{player.team} · {leagueLabel(player.league)}</p>
          <p>{positionLabel(player.pos)} · Age {player.age ?? '—'}</p>
        </div>
        <div className="rating">{formatScore(player.scores.overall)}<small>ScoutIQ</small></div>
      </div>
      <StatGrid keys={keys.slice(0,count)} stats={player.stats ?? detail?.stats} filters={context?.filters}/>
      <div className="reason">
        <h3>Why this player</h3>
        <RankingReason player={player} compact />
        <Evidence player={player} compact />
      </div>
      <div className="card-foot">
        <span>{formatSeason(season)}{!keys.includes('minutes') && ` · ${minutes?.toLocaleString() ?? '—'} min`}</span>
        <strong>Full profile <ArrowUpRight size={15}/></strong>
      </div>
    </button>
  )
}
