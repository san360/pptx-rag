import { ChangeEvent, FormEvent, useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'

import {
  SearchHit,
  SearchResponse,
  searchProjects,
  uploadDeckAsync,
} from './api'
import { DebugPane } from './components/DebugPane'
import { useProcessingEvents } from './hooks/useProcessingEvents'
import './styles.css'

export default function App() {
  const [searchResults, setSearchResults] = useState<SearchHit[]>([])
  const [searchMeta, setSearchMeta] = useState<SearchResponse | null>(null)
  const [query, setQuery] = useState('')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [debugOpen, setDebugOpen] = useState(false)
  const [activeJobId, setActiveJobId] = useState<string | null>(null)

  const { state: debugState, selectSlide, dispatch: debugDispatch } = useProcessingEvents(activeJobId)

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const response = await searchProjects(query)
      setSearchResults(response.items)
      setSearchMeta(response)
    } catch (searchError) {
      setError(searchError instanceof Error ? searchError.message : 'Search failed')
    } finally {
      setBusy(false)
    }
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedFile) {
      setError('Choose a PPTX file first')
      return
    }

    setBusy(true)
    setError(null)
    setDebugOpen(true)
    debugDispatch({ type: 'RESET' })

    try {
      const result = await uploadDeckAsync(selectedFile)
      setActiveJobId(result.job_id)
      debugDispatch({ type: 'JOB_CREATED', payload: { job_id: result.job_id, file_name: result.file_name } })
      setSelectedFile(null)
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : 'Upload failed')
    } finally {
      setBusy(false)
    }
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    const nextFile = event.target.files?.[0] || null
    setSelectedFile(nextFile)
  }

  // Auto-search when deck processing completes
  useEffect(() => {
    if (debugState.completed && debugState.deckId && debugState.fileName) {
      const autoQuery = debugState.fileName
      searchProjects(autoQuery).then(response => {
        setSearchResults(response.items)
        setSearchMeta(response)
        setQuery(autoQuery)
      }).catch(() => {})
    }
  }, [debugState.completed, debugState.deckId]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="app-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">Containerized roadmap extraction</p>
          <h1>PPTX RAG Control Room</h1>
          <p className="hero-copy">
            Upload a PPTX deck for processing, then ask natural-language questions. An LLM synthesizes the answer from Azure AI Search results.
          </p>
        </div>
        <div className="hero-panel">
          <span>{searchMeta ? `${searchMeta.total} results` : 'No search yet'}</span>
          <span>{searchMeta ? `Provider: ${searchMeta.provider}` : 'Search provider detected at runtime'}</span>
          <button
            className={`debug-toggle-btn ${debugOpen ? 'debug-toggle-btn--active' : ''}`}
            type="button"
            onClick={() => setDebugOpen(prev => !prev)}
          >
            {debugOpen ? '🔍 Debug ▾' : '🔍 Debug ▸'}
          </button>
        </div>
      </header>

      <main className="dashboard">
        <section className="panel controls-panel">
          <form className="search-form" onSubmit={handleSearch}>
            <label htmlFor="search">Search extracted projects</label>
            <div className="search-row">
              <input
                id="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="roadmap, zero trust, migration wave, Q3"
              />
              <button disabled={busy} type="submit">
                Search
              </button>
            </div>
          </form>

          <div className="sample-queries">
            <label>Sample queries</label>
            {[
              'List all the projects running late',
              'Summary of all the projects by status',
              'List risks by owner and severity for Phoenix CRM',
              'List milestones by owner status and date for Phoenix CRM',
            ].map((q) => (
              <div key={q} className="sample-query-row">
                <span className="sample-query-text">{q}</span>
                <button
                  type="button"
                  className="copy-btn"
                  title="Copy to clipboard"
                  onClick={() => navigator.clipboard.writeText(q)}
                >
                  ⎘
                </button>
                <button
                  type="button"
                  className="use-btn"
                  onClick={() => setQuery(q)}
                >
                  Use
                </button>
              </div>
            ))}
          </div>

          <form className="upload-form" onSubmit={handleUpload}>
            <label htmlFor="deck-upload">Upload a PPTX deck</label>
            <input id="deck-upload" accept=".pptx" onChange={onFileChange} type="file" />
            <button disabled={busy} type="submit">
              Upload And Process
            </button>
          </form>

          {error ? <p className="error-banner">{error}</p> : null}
        </section>

        <section className="panel results-panel">
          <div className="results-header">
            <h2>AI Search results</h2>
          </div>

          {searchMeta?.answer ? (
            <div className="answer-box">
              <h3>Answer</h3>
              <ReactMarkdown>{searchMeta.answer}</ReactMarkdown>
            </div>
          ) : null}

          {searchResults.length ? (
            <details className="raw-results-panel">
              <summary>View raw AI Search results ({searchResults.length} documents)</summary>
              <pre className="raw-results-json">{JSON.stringify(searchResults.map(h => h.raw_document), null, 2)}</pre>
            </details>
          ) : <p>Run a search or upload a PPTX to see AI Search results here.</p>}
        </section>
      </main>

      <DebugPane
        state={debugState}
        open={debugOpen}
        onToggle={() => setDebugOpen(prev => !prev)}
        onSelectSlide={selectSlide}
      />
    </div>
  )
}
