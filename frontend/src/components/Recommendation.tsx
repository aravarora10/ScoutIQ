import { formatScore, formatSeason, formatStat, getPrimaryStats, positionLabel, statDefinition } from '../roleStats'
import type { Bounds, ComponentKey, Explanation, PositionAdjustment, RankedPlayer, ReferencePlayerSummary } from '../types'

const components = {
  style_similarity: ['Style similarity', 'text-sky-300', 'Angular similarity of weighted, standardized playing patterns. 50 is neutral. Values above 50 indicate similar tendencies.'],
  quality_score: ['Performance', 'text-amber-300', 'Percentile for role-specific outcomes and efficiency against the unfiltered position group.'],
  role_fit: ['Role fit', 'text-violet-300', 'Percentile for the weighted scouting priorities within the full eligible position group.'],
  suitability_score: ['Tactical suitability', 'text-rose-300', 'How typical this statistical profile is for the requested role within its broad position group.'],
  trait_fit: ['Requested traits', 'text-teal-300', 'Percentile for the requested traits within the full eligible position group. Some traits use indirect measures.'],
} as const

export function boundsLabel(bounds: Bounds) {
  return [bounds.min != null && `≥ ${bounds.min}`, bounds.max != null && `≤ ${bounds.max}`].filter(Boolean).join(' · ')
}

export function cardKeys(role: string, context?: Explanation) {
  const required = Object.keys(context?.filters ?? {})
  const primary = getPrimaryStats(role).map(s => s.key)
  const extra = [...new Set([...(context?.highlights ?? []), ...primary])]
    .filter(key => !required.includes(key))
  // Never truncate filters. Reserve room for at least two supporting measures.
  const target = Math.max(4, required.length + 2)
  return [...required, ...extra.slice(0, target - required.length)]
}

type Stats = Record<string, number | null>
export function StatGrid({ keys, stats, filters = {} }: {
  keys: string[]; stats?: Stats; filters?: Record<string, Bounds>
}) {
  return <div className="stat-grid">
    {keys.map(key => {
      const { label, format } = statDefinition(key)
      const bounds = filters[key]
      return <div key={key} className="metric">
        <div className="text-[11px] font-medium text-zinc-400">{label}</div>
        <div className="mt-0.5 flex flex-wrap items-baseline gap-x-2 tabular-nums">
          <strong className="text-base font-semibold text-zinc-100">{formatStat(stats?.[key], format)}</strong>
          {bounds && <span className="text-xs text-sky-200">{boundsLabel(bounds)}</span>}
        </div>
      </div>
    })}
  </div>
}

function active(player: RankedPlayer) {
  const parts = player.components ?? {}
  return (Object.keys(parts) as ComponentKey[]).sort((a,b) => parts[b]!.points - parts[a]!.points)
}

const positionNames: Record<string, string> = {
  GK: 'Goalkeeper', CB: 'Centre-back', LCB: 'Left centre-back', RCB: 'Right centre-back',
  LB: 'Left-back', RB: 'Right-back', LWB: 'Left wing-back', RWB: 'Right wing-back',
  CDM: 'Defensive midfield', LDM: 'Left defensive midfield', RDM: 'Right defensive midfield',
  CM: 'Central midfield', LCM: 'Left central midfield', RCM: 'Right central midfield',
  LM: 'Left midfield', RM: 'Right midfield', CAM: 'Attacking midfield',
  LAM: 'Left attacking midfield', RAM: 'Right attacking midfield',
  LW: 'Left wing', RW: 'Right wing', ST: 'Striker', LS: 'Left striker', RS: 'Right striker', CF: 'Centre-forward',
}

const tierLabel = {
  direct: 'Direct position match', compatible: 'Compatible position', adjacent: 'Adjacent position',
  mismatch: 'Position mismatch', unknown: 'No usable position data', conflict: 'Conflicting position data',
  style_only: 'Position adjustment disabled for stylistic searches',
}

function PositionNote({ adjustment, compact = false }: { adjustment?: PositionAdjustment; compact?: boolean }) {
  if (!adjustment) return null
  const { tier, best, club, delta_points, base_points, factor } = adjustment
  const adjusted = factor < 1
  const label = tierLabel[tier]
  if (compact) {
    if (!adjusted && tier !== 'conflict' && tier !== 'unknown') return null
    return <p className="mt-1 text-xs text-orange-300">
      {label} · {adjusted ? `${delta_points.toFixed(1)} pts` : 'no adjustment'}
    </p>
  }
  return <div className="mt-3 text-xs leading-relaxed text-zinc-400">
    <p className="font-semibold text-zinc-200">{label} · {adjusted ? `${delta_points.toFixed(2)} pts` : 'no deduction'}</p>
    <>
      <p>FIFA best position · {best ? positionNames[best] : 'Unavailable'}<br />
        FIFA club position · {club ? positionNames[club] : 'Unavailable'}</p>
      <p>FIFA labels are supplementary evidence. They don’t verify tactical positioning.
        {' '}The closest credible label counts. Missing or conflicting evidence stays neutral for scoring.</p>
    </>
    {adjusted && <p className="mt-1 tabular-nums text-zinc-200">
      Base {base_points.toFixed(2)} × {factor.toFixed(2)} = {(base_points * factor).toFixed(2)} points.
      The contributions above include this adjustment.
    </p>}
  </div>
}

export function RankingReason({ player, next, compact }: { compact?: boolean; player: RankedPlayer; next?: RankedPlayer }) {
  const keys = active(player)
  if (!keys.length) return null
  const lead = keys[0]
  const advantage = (key: ComponentKey) => player.components![key]!.points - (next?.components?.[key]?.points ?? 0)
  const best = keys.reduce((a,b) => advantage(a) > advantage(b) ? a : b)
  const compare = next?.components && advantage(best) >= 0.05
  const part = player.components![lead]!
  if (compact && !part.imputed) {
    const score = (part.value * 100).toFixed(1)
    const descriptions = {
      style_similarity: part.value > .7 ? 'Shows similar playing patterns' :
        part.value > .5 ? 'Shares some playing patterns' : 'Shows limited stylistic overlap',
      role_fit: part.value >= .75 ? 'Ranks highly for your role priorities' : 'Fit for your role priorities',
      quality_score: part.value >= .75 ? 'Outperforms most peers in this role' : 'Performance against peers',
      suitability_score: 'Statistical fit for this role',
      trait_fit: part.value >= .75 ? 'Stands out for your preferred traits' : 'Fit for the requested traits',
    }
    return <div className="mt-3 text-xs leading-relaxed text-zinc-300">
      {descriptions[lead]} <span className={components[lead][1]}>({score}/100 · {part.points.toFixed(1)} pts)</span>
      {lead !== 'style_similarity' && player.components?.style_similarity && player.components.style_similarity.value <= .5 &&
        <p className="text-orange-300">Limited style overlap · {formatScore(player.components.style_similarity.value)}/100</p>}
      <PositionNote adjustment={player.position_adjustment} compact />
    </div>
  }
  return <div className="mt-3 text-xs leading-relaxed text-zinc-300">
    <span className={components[lead][1]}>{components[lead][0]} {(part.value * 100).toFixed(1)}/100</span> contributes {part.points.toFixed(1)} points.
    <PositionNote adjustment={player.position_adjustment} compact />
    {!compact && compare && keys.length > 1 && <div>Biggest edge over {next.player} · <span className={components[best][1]}>
      {components[best][0]} +{advantage(best).toFixed(1)} pts</span></div>}
  </div>
}

function display(stats: Stats | undefined, key: string) {
  return formatStat(stats?.[key], statDefinition(key).format)
}

export function Evidence({ player, reference, compact = false }: {
  player: RankedPlayer; reference?: ReferencePlayerSummary | null; compact?: boolean
}) {
  const e = player.evidence
  if (!e) return null
  return <div className="mt-2 space-y-1 text-xs leading-relaxed text-zinc-300">
    {(['strength','weakness'] as const).map(kind => {
      const item = e[kind]
      if (!item || (compact && kind === 'weakness' && e.strength)) return null
      const stat = statDefinition(item.key)
      const value = display(player.stats, item.key)
      const median = formatStat(item.median,stat.format)
      const actions: Record<string, string> = {
        goals_p90: `Scores ${value} goals per 90`,
        xa_p90: `Averages ${value} xA per 90`,
        key_passes_p90: `Makes ${value} key passes per 90`,
        successful_dribbles_p90: `Completes ${value} dribbles per 90`,
        tackles_won_p90: `Wins ${value} tackles per 90`,
        save_pct: `Saves ${value} of shots on target`,
      }
      return <p key={kind}>
        <span className={kind === 'strength' ? 'text-sky-200' : 'text-orange-300'}>
          {kind === 'strength' ? 'Strength' : 'Watch'} · </span>
        {actions[item.key] ?? `${stat.label} is ${value}`} vs a group median of {median}.
      </p>
    })}
    {!compact && reference && <div className="mt-3 border-t border-white/10 pt-3">
      <p className="mb-1 font-semibold text-zinc-100">Style comparison · {formatSeason(reference.season)} reference</p>
      {e.closest ? <table className="comparison">
        <thead><tr><th>Measure</th><th>{player.player}</th><th>{reference.player}</th></tr></thead>
        <tbody>{(['closest', 'difference'] as const).map(kind => {
          const key = e[kind]
          return key && <tr key={kind}>
            <th scope="row">{statDefinition(key).label}<small>{kind === 'closest' ? 'Closest measure' : 'Largest gap'}</small></th>
            <td>{display(player.stats,key)}</td><td>{display(reference.stats,key)}</td>
          </tr>
        })}</tbody>
      </table> : <p>No comparable style statistics available.</p>}
      <p className="mt-1 text-zinc-400">Gaps account for variation across the comparison group. A difference can reflect a different assignment.</p>
    </div>}
  </div>
}

export function Breakdown({ player, context }: { player: RankedPlayer; context?: Explanation }) {
  const keys = active(player)
  const factor = player.position_adjustment?.factor ?? 1
  const contextOnly = (['quality_score', 'suitability_score'] as const)
    .filter(k => !player.components?.[k] && player.scores[k] != null)
  return <section className="mt-6">
    <div className="mb-3 flex flex-wrap justify-between gap-2 font-semibold">
      <h3>How the score adds up</h3>
      <span className="text-[var(--volt)]">{formatScore(player.scores.overall)} / 100</span>
    </div>
    <div className="flex h-2 overflow-hidden rounded-full bg-zinc-800" aria-hidden>
      {keys.map(key => <div key={key} className={`bg-current ${components[key][1]}`} style={{width:`${player.components![key]!.points}%`}} />)}
    </div>
    {keys.map(key => {
      const [name, color, hint] = components[key]
      const part = player.components![key]!
      return <div key={key} className="border-b border-white/10 py-3">
        <div className="flex flex-wrap justify-between gap-x-2 text-sm font-semibold">
          <span className={color}>{name}</span>
          <span className="tabular-nums">{(part.value*100).toFixed(1)} × {Number((part.weight*100).toFixed(2))}%{factor < 1 && ` × ${factor.toFixed(2)}`} = {part.points.toFixed(2)} pts</span>
        </div>
        <p className="mt-1 text-xs leading-relaxed text-zinc-400">{hint} {part.imputed && 'Missing score replaced by the candidate median.'}</p>
      </div>
    })}
    <PositionNote adjustment={player.position_adjustment} />
    {contextOnly.length > 0 && <details className="mt-3 text-xs text-zinc-400">
      <summary className="cursor-pointer">Additional scores · zero weight in this search</summary>
      {contextOnly.map(key => <p key={key} className="mt-2">
        <span className={components[key][1]}>{components[key][0]} {formatScore(player.scores[key])}/100</span>
        {' · '}{components[key][2]}
      </p>)}
    </details>}
    <p className="mt-2 text-xs leading-relaxed text-zinc-400">
      {context && `${context.pool_size} eligible players after filters. Percentiles use the full ${context.includes_wide_midfielders ? 'forward and wide midfielder' : positionLabel(context.position)} group of ${context.population_size} before request filters. `}
      {context?.eligibility && context.eligibility + ' '}
      Points use unrounded scores. Missing components share their weight across available scores.
    </p>
  </section>
}
