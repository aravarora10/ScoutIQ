import { Crest, Flag, photoFor, Credits } from './PlayerAssets'
import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { PlayerAvatar } from './PlayerAvatar'
import {
  formatRoleLabel,
  positionLabel, leagueLabel, statDefinition,
  formatSeason,
  formatStat,
  getDetailStats,
} from '../roleStats'
import { Breakdown, RankingReason, cardKeys, Evidence, StatGrid } from './Recommendation'
import type { Explanation, PlayerDetail, RankedPlayer, ReferencePlayerSummary } from '../types'

interface PlayerDetailModalProps {
  player: RankedPlayer | null
  reference?: ReferencePlayerSummary | null
  detail?: PlayerDetail
  loadingDetail?: boolean
  context?: Explanation
  role: string
  index: number
  rankings: RankedPlayer[]
  select: (player: RankedPlayer) => void
  onClose: () => void
}

export function PlayerDetailModal({
  player,
  reference,
  detail: profile,
  context,
  loadingDetail = false,
  role,
  index, rankings, select, onClose,
}: PlayerDetailModalProps) {
  const panel = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = panel.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  useEffect(() => { panel.current?.scrollTo(0, 0) }, [index])

  const person = player ?? reference
  const name = person?.player ?? ''
  const team = person?.team ?? ''
  const league = person?.league ?? ''
  const pos = person?.pos ?? ''
  const age = person?.age
  // A shared source ID can return a different person from the history endpoint.
  const sameIdentity = profile?.player === name && profile?.born === person?.born &&
    profile?.nation === person?.nation
  const detail = sameIdentity ? profile : undefined
  const season = person?.season ?? detail?.season
  const minutes = person?.minutes ?? detail?.minutes
  const stats = person?.stats ?? detail?.stats
  const selected = [...new Set([...cardKeys(role, context), ...(context?.emphasis ?? [])])]
  const statsList = getDetailStats(role).filter(stat => !selected.includes(stat.key))
  const isReferenceView = player === null && reference != null

  return (
    <dialog className="profile" ref={panel} aria-label={`${name} player profile`}
      onCancel={onClose} onClick={e => { if (e.target === panel.current) onClose() }}>
      <div className="panel-body">
        <nav>
          {player && <>
            <button disabled={!index} aria-label="Previous player" onClick={() => select(rankings[index-1])}><ArrowLeft size={18}/></button>
            Rank {index+1} of {rankings.length}
            <button disabled={index === rankings.length-1} aria-label="Next player" onClick={() => select(rankings[index+1])}><ArrowRight size={18}/></button>
          </>}
          <button aria-label="Close player details" onClick={onClose}><X size={20}/></button>
        </nav>
        {/* Header */}
        <div className="flex items-center gap-4">
          <PlayerAvatar photo={photoFor(person)}
            name={name}
            pos={pos}
            size="lg"
          />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-white"><Flag nation={person?.nation} />{name}</h2>
              {isReferenceView && (
                <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-xs font-medium text-sky-300 ring-1 ring-sky-500/30">
                  Reference
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-zinc-400">
              <Crest team={team} />{team} • {leagueLabel(league)}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-zinc-300">
              <span className="rounded-md bg-zinc-800 px-2 py-0.5 font-medium">{positionLabel(pos)}</span>
              <span>Age {age != null ? Math.round(age) : '—'}</span>
              {season != null && <span>• {formatSeason(season)} stats</span>}
              {!selected.includes('minutes') && minutes != null && <span>• {Math.round(minutes).toLocaleString()} min</span>}
            </div>
          </div>
        </div>

        <p className="mt-3 text-xs text-zinc-400">
          Preferred foot · {person?.preferred_foot ?? 'Unknown'} (supplementary FIFA data)
        </p>
        <section className="mt-6">
          <h3 className="mb-3 font-semibold">{player ? 'Why this player?' : 'Reference statistics'}</h3>
          <StatGrid keys={selected} stats={stats} filters={player ? context?.filters : undefined} />
          {player && <RankingReason player={player} next={rankings[index+1]} />}
          {player && <Evidence player={player} reference={reference} />}
        </section>
        {player && <Breakdown player={player} context={context} />}

        {/* Role-specific statistics */}
        <section className="mt-6">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              {formatRoleLabel(role)} Statistics
            </h3>
            {season != null && (
              <span className="text-xs text-zinc-500">{formatSeason(season)} season</span>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
            {statsList.map((stat) => (
              <div
                key={stat.key}
                className="rounded-xl border border-white/5 bg-black/25 px-3 py-2.5"
              >
                <div className="text-[11px] text-zinc-400">{statDefinition(stat.key).label}</div>
                <div className="mt-0.5 text-base font-semibold text-white">
                  {loadingDetail && !stats ? (
                    <span className="inline-block h-4 w-10 animate-pulse rounded bg-zinc-800" />
                  ) : (
                    formatStat(stats?.[stat.key], stat.format)
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Season history */}
        {detail && detail.season_history.length > 0 && (
          <section className="mt-6">
            <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Season History
            </h3>
            <div className="space-y-2">
              {detail.season_history.map((entry, idx) => (
                <div
                  key={`${entry.season}-${entry.team}-${idx}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/5 bg-black/20 px-3.5 py-2.5 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    <span className="font-semibold text-zinc-200">
                      {formatSeason(entry.season)}
                    </span>
                    <span className="text-zinc-400">{entry.team}</span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-zinc-300">
                    <span>{entry.minutes != null ? `${Math.round(entry.minutes)} min` : '—'}</span>
                    {!pos.toUpperCase().startsWith('GK') && (
                      <span>
                        {entry.goals != null ? Math.round(entry.goals) : '—'}G /{' '}
                        {entry.assists != null ? Math.round(entry.assists) : '—'}A
                      </span>
                    )}
                    {entry.rating != null && (
                      <span className="rounded bg-sky-500/15 px-1.5 py-0.5 font-medium text-sky-300">
                        Season rating {entry.rating.toFixed(2)}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        <p className="mt-6 text-xs leading-relaxed text-zinc-400">
          Players need 630 minutes. Filters determine eligibility. Style similarity does not predict success.
          xA means expected assists. Per-90 figures are rates, not season totals.
          Positions are broad dataset tags. Players with different tactical assignments can have similar statistics.
          Progression, ball carrying and press resistance use statistical proxies. League strength is unadjusted.
          A dash means unavailable. Some scoring inputs use median estimates.
        </p>
        <Credits person={person} />
      </div>
    </dialog>
  )
}
