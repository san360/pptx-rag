export type VisualAsset = {
  slide_number: number
  kind: string
  relative_path: string
}

export type SlideSummary = {
  slide_number: number
  title: string
  summary: string
  visual_analysis?: string | null
  notes?: string | null
  visual_heavy: boolean
  assets: VisualAsset[]
}

export type Milestone = {
  name: string
  date?: string | null
  status?: string | null
  owner?: string | null
  description?: string | null
}

export type RiskItem = {
  description: string
  severity?: string | null
  mitigation?: string | null
  owner?: string | null
}

export type ProcessedDeck = {
  id: string
  file_name: string
  source_path: string
  project_name: string
  project_status: 'on-track' | 'watch' | 'at-risk' | 'unknown'
  current_phase?: string | null
  project_summary: string
  technologies: string[]
  milestones: Milestone[]
  risks: RiskItem[]
  slide_summaries: SlideSummary[]
  full_text: string
}

export type SearchHit = {
  id: string
  deck_id: string
  file_name: string
  source_path?: string | null
  project_name: string
  project_status: 'on-track' | 'watch' | 'at-risk' | 'unknown'
  current_phase?: string | null
  slide_number?: number | null
  title: string
  citation: string
  content: string
  project_summary?: string | null
  notes?: string | null
  visual_analysis?: string | null
  technologies: string[]
  milestone_names: string[]
  risk_descriptions: string[]
  rendered_asset_path?: string | null
  search_score?: number | null
  reranker_score?: number | null
  caption?: string | null
  provider: string
  raw_document: Record<string, unknown>
}

export type SearchResponse = {
  total: number
  provider: string
  answer?: string | null
  items: SearchHit[]
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || ''

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, init)
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`)
  }
  return response.json() as Promise<T>
}

export async function fetchProjects(): Promise<ProcessedDeck[]> {
  return request<ProcessedDeck[]>('/api/projects')
}

export async function searchProjects(query: string): Promise<SearchResponse> {
  return request<SearchResponse>(`/api/projects/search?q=${encodeURIComponent(query)}`)
}

export async function uploadDeck(file: File): Promise<ProcessedDeck> {
  const body = new FormData()
  body.append('file', file)

  return request<ProcessedDeck>('/api/process/upload', {
    method: 'POST',
    body,
  })
}

export type UploadJobResponse = {
  job_id: string
  file_name: string
}

export async function uploadDeckAsync(file: File): Promise<UploadJobResponse> {
  const body = new FormData()
  body.append('file', file)

  return request<UploadJobResponse>('/api/process/upload', {
    method: 'POST',
    body,
  })
}

export function assetUrl(relativePath: string): string {
  return `${apiBaseUrl}/files/${relativePath}`
}
