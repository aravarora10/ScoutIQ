import { Shield } from 'lucide-react'
import { useState } from 'react'
import nations from '../../../data/metadata/nations_meta.json'
import type { RankedPlayer, ReferencePlayerSummary } from '../types'

type Identity = RankedPlayer | ReferencePlayerSummary
type ReviewedPhoto = {
  title: string
  attribution: string
  source_page_url: string
  license: string
  license_url: string
  modification: string
  credit: string
  image_url: string
  framing?: number[] | null
}

// Private identity indexes are optional. Never bundle the other collection manifests.
type Club = { crest_url: string | null; slug: string; source: string | null; license: string | null }
const clubs = Object.values(import.meta.glob<Record<string, Club>>(
  '../../../data/metadata/clubs_meta.json', { eager: true, import: 'default' },
))[0] ?? {}
const index = Object.values(import.meta.glob<Record<string, ReviewedPhoto>>(
  '../../../data/metadata/photo_index.json', { eager: true, import: 'default' },
))[0] ?? {}

export function photoFor(person?: Identity | null): ReviewedPhoto | undefined {
  if (!person?.id) return
  const key = [person.id, person.born, person.nation, person.player].join('|')
  const approved = index[key]
  if (approved && /^\/photos\/[a-f0-9]{20}\.webp$/.test(approved.image_url)) return approved
}

export function Flag({ nation }: { nation?: string | null }) {
  const item = nation && nations[nation as keyof typeof nations]
  if (!item) return null
  return <img src={`/flags/${item.flag_code}.svg`} alt={item.name} title={item.name}
    width="20" height="15" loading="lazy" className="mr-1.5 inline-block rounded-sm align-middle" />
}

function crestFor(team: string) {
  const club = clubs[team]
  if (club?.crest_url && club.crest_url === `/crests/${club.slug}.png`) return club
}

export function Crest({ team }: { team: string }) {
  const [failed, setFailed] = useState('')
  const club = crestFor(team)
  const style = 'mr-1 inline-block h-4 w-4 shrink-0 align-middle text-zinc-400'
  return club?.crest_url && failed !== team
    ? <img className={style} src={club.crest_url} alt="" loading="lazy" onError={() => setFailed(team)} />
    : <Shield className={style} aria-hidden />
}

export function Credits({ person }: { person?: Identity | null }) {
  const photo = photoFor(person)
  const club = person && crestFor(person.team)
  if (!photo && !club) return null
  return <details className="mt-4 break-words border-t border-white/10 pt-3 text-xs text-zinc-400 [&_a]:underline">
    <summary className="mb-1 cursor-pointer text-zinc-300">Image credits and licences</summary>
    {photo && <p><a href={photo.source_page_url} target="_blank" rel="noreferrer">{photo.title}</a> by {photo.attribution}
      {' · '}<a href={photo.license_url} target="_blank" rel="noreferrer">{photo.license}</a>
      {' · '}Wikimedia Commons · {photo.modification}{photo.credit && !['Own work', photo.attribution].includes(photo.credit) && ` · ${photo.credit}`}</p>}
    {club?.source && <p><a href={club.source} target="_blank" rel="noreferrer">{person?.team} crest</a>
      {' · '}{club.license} · Club trademark</p>}
  </details>
}
