export type SearchMode = 'role_search' | 'stylistic' | 'replacement' | 'auto'

export interface ScoreBreakdown {
  trait_fit?: number | null
  overall: number | null
  role_fit: number | null
  quality_score: number | null
  suitability_score: number | null
  style_similarity: number | null
  reference_cosine: number | null
  reference_season: number | null
}

export interface PositionAdjustment {
  best: string | null
  club: string | null
  tier: 'direct' | 'compatible' | 'adjacent' | 'mismatch' | 'unknown' | 'conflict' | 'style_only'
  factor: number
  base_points: number
  delta_points: number
}

export interface RankedPlayer {
  preferred_foot?: 'Left' | 'Right' | null
  position_adjustment?: PositionAdjustment
  minutes?: number | null
  season?: number | null
  stats?: Record<string, number | null>
  components?: Partial<Record<ComponentKey, Component>>
  evidence?: {
    strength?: { key: string; median: number }
    weakness?: { key: string; median: number }
    closest?: string
    difference?: string
  }
  id: number | null
  player: string
  nation?: string | null
  born?: number | null
  team: string
  league: string
  age: number | null
  pos: string
  search_mode: SearchMode
  scout_score: number | null
  scores: ScoreBreakdown
}

export interface ReferencePlayerSummary {
  preferred_foot?: 'Left' | 'Right' | null
  stats?: Record<string, number | null>
  id: number | null
  player: string
  nation?: string | null
  born?: number | null
  team: string
  league: string
  pos: string
  age: number | null
  season: number | null
  minutes: number | null
}

export interface ParsedRequest {
  unsupported_requirements?: string[]
  preferred_foot?: 'Left' | 'Right' | null
  role: string
  player_reference: string | null
  search_mode: SearchMode
  age_preference: string
  min_age: number | null
  max_age: number | null
  statistical_filters: Record<string, number | null>
  trait_adjustments: Record<string, number>
  priority_adjustments: Record<string, number>
}

export interface ResolvedCriteria {
  explicit_role?: boolean
  preferred_foot?: 'Left' | 'Right' | null
  role: string
  position: string
  age: { min: number | null; max: number | null }
  priorities: Record<string, number>
  statistical_filters: Record<string, number>
  player_reference?: string | null
  search_mode: SearchMode
}

export interface ScoutResponse {
  explanation?: Explanation
  parsed_request: ParsedRequest
  resolved_criteria: ResolvedCriteria
  search_mode: SearchMode
  reference_player: ReferencePlayerSummary | null
  count: number
  rankings: RankedPlayer[]
}

export interface SeasonHistoryEntry {
  season: number | null
  team: string
  league: string
  pos: string
  age: number | null
  minutes: number | null
  goals: number | null
  assists: number | null
  rating: number | null
}

export interface PlayerDetail {
  preferred_foot?: 'Left' | 'Right' | null
  id: number
  player: string
  nation?: string | null
  born?: number | null
  team: string
  league: string
  pos: string
  age: number | null
  season: number | null
  minutes: number | null
  stats: Record<string, number | null>
  season_history: SeasonHistoryEntry[]
}

export interface RoleOption {
  id: string
  label: string
  position: string
  max_age: number | null
  default_priorities: Record<string, number>
}

export type ComponentKey = 'style_similarity' | 'quality_score' | 'role_fit' | 'suitability_score' | 'trait_fit'
export type Component = { weight: number; value: number; points: number; imputed: boolean }
export type Bounds = { min?: number; max?: number }
export interface Explanation {
  notice?: string | null
  eligibility?: string | null
  includes_wide_midfielders?: boolean
  filters: Record<string, Bounds>
  highlights: string[]
  emphasis: string[]
  position: string
  pool_size: number
  population_size: number
}
