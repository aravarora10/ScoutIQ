import { ResultsTable } from './components/ResultsTable'
import { ArrowUpRight, LayoutGrid, Table2, SlidersHorizontal, X, Search, CalendarDays } from 'lucide-react'
import { useRef, useCallback, useEffect, useState } from 'react'
import { ApiError, checkHealth, fetchPlayerDetail, scoutPlayers } from './api'
import { boundsLabel } from './components/Recommendation'
import { PlayerCard } from './components/PlayerCard'
import { PlayerDetailModal } from './components/PlayerDetailModal'
import { ReferencePlayerCard } from './components/ReferencePlayerCard'
import { SearchPrompt } from './components/SearchPrompt'
import { formatRoleLabel, formatSearchMode, formatSeason, statDefinition } from './roleStats'
import type { PlayerDetail, RankedPlayer, ScoutResponse } from './types'

const EXAMPLE_PROMPTS = [
  'Find a young defensive midfielder to replace Rodri',
  'Creative midfielder like Kevin De Bruyne with at least 8 assists',
  'Fast young winger who loves to dribble',
  'Ball-playing centre-back under 25 similar to Virgil van Dijk',
  'Experienced goalkeeper with strong shot-stopping',
]

export default function App() {
  const [originalQuery, setOriginalQuery] = useState('')
  const [result, setResult] = useState<ScoutResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [latestSeason, setLatestSeason] = useState<number | null>(null)

  const [detailsById, setDetailsById] = useState<Record<number, PlayerDetail>>({})
  const [loadingIds, setLoadingIds] = useState<Record<number, boolean>>({})

  const [selectedPlayer, setSelectedPlayer] = useState<RankedPlayer | null>(null)
  const [viewingReference, setViewingReference] = useState(false)

  const [table, setTable] = useState(false)
  const editor = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    checkHealth()
      .then((h) => setLatestSeason(h.latest_season))
      .catch(() => {
        // Silently defer error until user submits a search
      })
  }, [])

  const loadDetails = useCallback(async (ids: number[]) => {
    const uniqueIds = Array.from(new Set(ids))
    if (uniqueIds.length === 0) return

    setLoadingIds((prev) => {
      const next = { ...prev }
      uniqueIds.forEach((id) => {
        next[id] = true
      })
      return next
    })

    await Promise.allSettled(
      uniqueIds.map(async (id) => {
        try {
          const detail = await fetchPlayerDetail(id)
          setDetailsById((prev) => ({ ...prev, [id]: detail }))
        } catch {
          // Graceful fallback: card keeps showing core ranking info with "—" stats
        } finally {
          setLoadingIds((prev) => {
            const next = { ...prev }
            delete next[id]
            return next
          })
        }
      }),
    )
  }, [])

  const handleSearch = useCallback(
    async (query: string) => {
      editor.current?.close()
      window.scrollTo(0, 0)
      setOriginalQuery(query)
      setLoading(true)
      setError(null)
      setSelectedPlayer(null)
      setViewingReference(false)

      try {
        const data = await scoutPlayers(query)
        setResult(data)

        const idsToFetch: number[] = []
        if (data.reference_player?.id != null) {
          idsToFetch.push(data.reference_player.id)
        }
        data.rankings.forEach((p) => {
          if (p.id != null) idsToFetch.push(p.id)
        })
        void loadDetails(idsToFetch)

      } catch (err) {
        setResult(null)
        if (err instanceof ApiError) {
          setError(err.message)
        } else {
          setError('Something went wrong while scouting. Please try again.')
        }
      } finally {
        setLoading(false)
      }
    },
    [loadDetails],
  )

  const handleReset = () => {
    window.scrollTo(0, 0)
    setResult(null)
    setError(null)
    setOriginalQuery('')
    setSelectedPlayer(null)
    setViewingReference(false)
  }

  const activeRole = result?.resolved_criteria.role ?? result?.parsed_request.role ?? 'creative_midfielder'
  const showHome = !result && !loading && !error

  const statFilterBadges = Object.entries(result?.explanation?.filters ?? {})
    .map(([key, bounds]) => `${statDefinition(key).label} ${boundsLabel(bounds)}`)
  const traits = Object.entries(result?.parsed_request.trait_adjustments ?? {})
    .filter(([, weight]) => weight > 0).map(([key]) => formatRoleLabel(key))

  const age = result?.resolved_criteria.age
  const foot = result?.resolved_criteria.preferred_foot
  const unsupported = result?.parsed_request.unsupported_requirements ?? []
  const chips = result ? [
    formatSearchMode(result.search_mode), formatRoleLabel(activeRole) + (result.resolved_criteria.explicit_role ? ' · required' : ' · inferred'),
    age?.max != null && `Age ≤ ${age.max}`, age?.min != null && `Age ≥ ${age.min}`,
    foot && `${foot}-footed · FIFA`, ...statFilterBadges, ...traits,
    ...Object.entries(result.parsed_request.priority_adjustments ?? {})
      .filter(([, value]) => value !== 0).map(([key, value]) => formatRoleLabel(key) + (value > 0 ? ' ↑' : ' ↓')),
  ].filter(Boolean) : []
  const rankings = result?.rankings ?? []
  const index = selectedPlayer ? rankings.indexOf(selectedPlayer) : -1
  const season = latestSeason ?? rankings[0]?.season
  const search = { loading, initialValue: originalQuery, onSubmit: handleSearch }
  return (
    <div className={showHome ? 'landing' : 'results'}>
      <header><div className="wrap mast">
        <button className="wordmark" aria-label="ScoutIQ home" onClick={handleReset} disabled={loading}>
          <svg width="32" height="32" viewBox="0 0 32 32" fill="currentColor" aria-hidden>
            <path d="M9 2H32L27 9H12L10 13H25L15 30H0L4 23H12L14 20H0Z" />
            <path d="M26 19H32L26 30H20Z" />
          </svg>
          <span>SCOUTIQ</span>
        </button>
        {!showHome && <>
          <SearchPrompt key={originalQuery} {...search} compact />
          <button className="mobile-search" disabled={loading} onClick={() => editor.current?.showModal()}>
            <Search size={17} /> Edit search
          </button>
        </>}
        {season != null && <span className="season"><CalendarDays size={15} /> {formatSeason(season)} <span>season</span></span>}
      </div></header>
      {showHome ? <main className="home">
        <div className="pitch" aria-hidden />
        <div className="intro">
          <p className="kicker">Football scouting</p>
          <h1>Find your next signing<span>.</span></h1>
          <p>Tell us who you’re looking for. Use a name, a playing style or specific stats.</p>
          <SearchPrompt onSubmit={handleSearch} />
          <div className="examples">
            {EXAMPLE_PROMPTS.map((prompt, i) => <button key={prompt} title={prompt} onClick={() => handleSearch(prompt)}>
              {['Replace Rodri', 'Play like De Bruyne', 'Fast young winger', 'Next Van Dijk', 'Shot-stopper'][i]}
              <ArrowUpRight size={14} />
            </button>)}
          </div>
        </div>
        <footer>5 European leagues <i /> 11 scouting roles <i /> 630+ minutes</footer>
      </main> : <main className="wrap">
        <dialog ref={editor} className="editor" aria-label="Edit search" onClick={e => {
          if (e.target === editor.current) editor.current.close()
        }}>
          <div>
            <div className="toolbar"><h2>Edit search</h2><button aria-label="Close" onClick={() => editor.current?.close()}><X /></button></div>
            <details className="full-query"><summary>Original request</summary><p>{originalQuery}</p></details>
            <p>Change the age, role or statistics in your request and search again.</p>
            <SearchPrompt key={originalQuery} {...search} />
          </div>
        </dialog>
        {loading ? <p role="status" className="message">Interpreting your request and ranking players… This can take up to 15 seconds.</p> :
          error ? <div className="message"><h2 role="alert">Scouting request failed</h2><p>{error}</p>
            <button onClick={() => handleSearch(originalQuery)}>Try again</button> · <button onClick={handleReset}>Back to home</button></div> :
          result && <>
            <div className="criteria">
              <div>{chips.map((chip,i) => <span key={i}>{chip}</span>)}</div>
              <button onClick={() => editor.current?.showModal()}><SlidersHorizontal size={15}/> Edit request</button>
            </div>
            <aside className="criteria-note">
              <span>{season ? formatSeason(season) : 'Latest season'} · 630+ minutes. Unlisted filters aren’t applied.</span>
              {result.parsed_request.age_preference && result.parsed_request.age_preference !== 'any' &&
                <span> Age range interprets “{result.parsed_request.age_preference}”.</span>}
              {result.resolved_criteria.explicit_role && <span> Role screened using position labels and statistical proxies.</span>}
              {!!rankings.length && result.explanation?.notice && <strong role="status"> {result.explanation.notice}</strong>}
              {foot && <span> FIFA foot data is supplementary. Players with unknown preferred foot are excluded.</span>}
              {unsupported.length > 0 && <strong role="status"> Not applied · {unsupported.join(' · ')}</strong>}
            </aside>
            {result.reference_player && <ReferencePlayerCard reference={result.reference_player}
              context={result.explanation} role={activeRole} latestSeason={latestSeason}
              detail={result.reference_player.id != null ? detailsById[result.reference_player.id] : undefined}
              onClick={() => setViewingReference(true)} />}
            {!rankings.length ? <div className="message"><h2>No players matched</h2>
              {result.explanation?.notice ?? 'No eligible player met all applied criteria. No filters were relaxed.'}</div> : <>
              <div className="toolbar">
                <h1>Recommendations <sup>{rankings.length}</sup></h1>
                <div className="toggle">
                  <button aria-label="Cards" aria-pressed={!table} onClick={() => setTable(false)}><LayoutGrid size={16}/><span>Cards</span></button>
                  <button aria-label="Table" aria-pressed={table} onClick={() => setTable(true)}><Table2 size={16}/><span>Table</span></button>
                </div>
              </div>
              {table ? <ResultsTable role={activeRole} result={result} select={setSelectedPlayer}/> :
                <section className="players">{rankings.map((player, i) =>
                  <PlayerCard key={i} player={player} rank={i+1} role={activeRole}
                    detail={player.id != null ? detailsById[player.id] : undefined}
                    context={result.explanation} onClick={() => setSelectedPlayer(player)}/>
                )}</section>}
              <p className="limitations">Players need at least 630 minutes. Filters determine eligibility.
                Broad position tags can produce matches across tactical positions.
                {result.reference_player && ' Style similarity uses a 0–100 scale with 50 as neutral. It does not predict success.'}</p>
            </>}
          </>}
      </main>}
      {/* Detail Modal */}
      {(selectedPlayer || (viewingReference && result?.reference_player)) && (
        <PlayerDetailModal
          player={selectedPlayer}
          index={index} rankings={rankings} select={setSelectedPlayer}
          reference={result?.reference_player}
          context={result?.explanation}
          detail={
            selectedPlayer?.id != null
              ? detailsById[selectedPlayer.id]
              : viewingReference && result?.reference_player?.id != null
                ? detailsById[result.reference_player.id]
                : undefined
          }
          loadingDetail={
            selectedPlayer?.id != null
              ? Boolean(loadingIds[selectedPlayer.id])
              : viewingReference && result?.reference_player?.id != null
                ? Boolean(loadingIds[result.reference_player.id])
                : false
          }
          role={activeRole}
          onClose={() => {
            setSelectedPlayer(null)
            setViewingReference(false)
          }}
        />
      )}
    </div>
  )
}
