import { useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import { formatScore, formatStat, statDefinition } from '../roleStats'
import type { ScoutResponse, RankedPlayer } from '../types'
import { photoFor, Flag } from './PlayerAssets'
import { PlayerAvatar } from './PlayerAvatar'
import { cardKeys } from './Recommendation'

export function ResultsTable({ result, role, select }: {
  result: ScoutResponse; role: string; select: (player: RankedPlayer) => void
}) {
  const [sort, setSort] = useState({ key: 'rank', asc: true })
  const stats = cardKeys(role, result.explanation)
  const minutesColumn = stats.indexOf('minutes')
  const fields = ['rank', 'player', 'age', ...stats.slice(0, 4), 'score']
  const labels: Record<string, string> = { rank: '#', player: 'Player', age: 'Age', score: 'Score' }
  const rows = result.rankings.map((player, index) => {
    const { key } = sort
    const value = key === 'rank' ? index : key === 'player' ? player.player :
      key === 'age' ? player.age : key === 'score' ? player.scores.overall : player.stats?.[key]
    return { player, index, value }
  })
  rows.sort(({ value: a }, { value: b }) => {
    if (a == null || b == null) return Number(a == null) - Number(b == null)
    return (sort.asc ? 1 : -1) * (typeof a === 'string' ? a.localeCompare(String(b)) : a - Number(b))
  })
  return <table className="lineup">
    <thead><tr>{fields.map(key => {
      const active = sort.key === key
      const Icon = !active ? ArrowUpDown : sort.asc ? ArrowUp : ArrowDown
      return <th key={key} aria-sort={!active ? 'none' : sort.asc ? 'ascending' : 'descending'}>
        <button onClick={() => setSort({ key, asc: active ? !sort.asc : ['rank','player','age'].includes(key) })}>
          {labels[key] ?? statDefinition(key).label} <Icon size={13} />
        </button>
      </th>
    })}</tr></thead>
    <tbody>{rows.map(({ player: p, index }) => <tr key={index} onClick={() => select(p)}>
      <td>{index + 1}</td>
      <td><button onClick={e => { e.stopPropagation(); select(p) }}>
        <PlayerAvatar photo={photoFor(p)} pos={p.pos} name={p.player} size="sm" />
        <span><Flag nation={p.nation} />{p.player}<small>{p.team}<span className={minutesColumn >= 0 && minutesColumn < 4 ? 'minutes-col-' + minutesColumn : ''}> · {p.minutes?.toLocaleString() ?? '—'} min</span></small></span>
      </button></td>
      <td>{p.age ?? '—'}</td>
      {stats.slice(0, 4).map(key => <td key={key}>{formatStat(p.stats?.[key], statDefinition(key).format)}</td>)}
      <td>{formatScore(p.scores.overall)}</td>
    </tr>)}</tbody>
  </table>
}
