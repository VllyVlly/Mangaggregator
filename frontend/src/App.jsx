import { useEffect, useState } from 'react'
import SearchForm from './components/SearchForm.jsx'
import WorkCard from './components/WorkCard.jsx'
import {
  createDiscoveryJob,
  getDiscoveryJob,
  getLookups,
  getWorkDetails,
  searchWorks,
} from './api/client.js'

const QUEUE_STORAGE_KEY = 'mangaggregator.discoveryQueue'

function readQueue() {
  try {
    const savedQueue = JSON.parse(localStorage.getItem(QUEUE_STORAGE_KEY) || '[]')
    return Array.isArray(savedQueue) ? savedQueue : []
  } catch {
    return []
  }
}

function toWorkCard(result) {
  if (result.metadata) {
    return {
      ...result.metadata,
      work_id: result.work_id,
    }
  }

  return result
}

function externalUrl(value) {
  try {
    const parsed = new URL(value)
    return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : null
  } catch {
    return null
  }
}

function shortDomain(source) {
  const domain = source.domain_name || ''
  const cleanDomain = domain.replace(/^www\./i, '')
  return cleanDomain.length > 30 ? `${cleanDomain.slice(0, 27)}…` : cleanDomain
}

function displayUrl(value) {
  try {
    const parsed = new URL(value)
    const text = `${parsed.hostname.replace(/^www\./i, '')}${parsed.pathname}${parsed.search}`
    return text.length > 54 ? `${text.slice(0, 51)}…` : text
  } catch {
    return value
  }
}

function formatDate(value) {
  if (!value) return 'Recently submitted'
  const dateValue = value.includes('T') ? value : `${value.replace(' ', 'T')}Z`
  const date = new Date(dateValue)
  return Number.isNaN(date.getTime()) ? 'Recently submitted' : date.toLocaleString()
}

function Header({ page, setPage, activeSearchCount }) {
  const navClass = (target) =>
    `rounded-full px-4 py-2 text-sm font-medium transition ${page === target
      ? 'bg-violet-50 text-violet-700'
      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-950'}`

  return (
    <header className="border-b border-slate-200/80 bg-white/90">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4 sm:px-8">
        <button
          className="flex items-center gap-3 text-left"
          onClick={() => setPage('home')}
          type="button"
        >
          <span className="grid size-9 place-items-center rounded-xl bg-violet-600 text-sm font-bold text-white">
            M
          </span>
          <span className="text-base font-semibold tracking-tight text-slate-950">
            Manga Finder
          </span>
        </button>

        <nav className="flex items-center gap-1" aria-label="Main navigation">
          <button className={navClass('home')} onClick={() => setPage('home')} type="button">
            Home
          </button>
          <button className={navClass('search')} onClick={() => setPage('search')} type="button">
            Search
          </button>
          <button className={navClass('queue')} onClick={() => setPage('queue')} type="button">
            Queue
            {activeSearchCount > 0 && (
              <span className="ml-2 rounded-full bg-violet-600 px-2 py-0.5 text-xs text-white">
                {activeSearchCount}
              </span>
            )}
          </button>
        </nav>
      </div>
    </header>
  )
}

function SearchPage({
  query,
  onQueryChange,
  filters,
  onFilterChange,
  lookups,
  lookupError,
  onSearch,
  state,
  error,
  results,
  discoveryJob,
  total,
  pageNumber,
  totalPages,
  onPageChange,
  onSelectWork,
}) {
  const busy = state === 'loading' || state === 'starting'
  const discoveryActive = discoveryJob && ['pending', 'processing'].includes(discoveryJob.status)
  const discoveredWorks = discoveryJob?.status === 'completed'
    ? (discoveryJob.results || []).map(toWorkCard)
    : []
  const visibleWorks = discoveryJob?.status === 'completed' ? discoveredWorks : results

  return (
    <section className="mx-auto max-w-5xl px-5 py-10 sm:px-8 sm:py-14">
      <div className="mb-8">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-violet-600">Explore the catalog</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">
          Search for a story
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">
          Search saved works first. If there are no matches, we’ll look across the web and keep the search in your queue.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
        <SearchForm
          query={query}
          onQueryChange={onQueryChange}
          filters={filters}
          onFilterChange={onFilterChange}
          lookups={lookups}
          onSubmit={onSearch}
          busy={busy}
        />
      </div>
      {lookupError && <p className="mt-3 text-sm text-amber-700">Search filters could not be loaded: {lookupError}</p>}

      <div className="mt-8" aria-live="polite">
        {state === 'loading' && <MessageCard title="Checking the catalog…" />}
        {state === 'starting' && (
          <MessageCard title="No matches found. Searching the web now…">
            Your search has been added to the queue. You can keep browsing while we look.
          </MessageCard>
        )}
        {discoveryActive && (
          <MessageCard title="No saved matches. Searching the web now…">
            This search is in your queue. We’ll let you know when it’s finished.
          </MessageCard>
        )}
        {discoveryJob?.status === 'failed' && (
          <MessageCard title="The web search couldn’t be completed." tone="error">
            {discoveryJob.error || 'Try searching again in a little while.'}
          </MessageCard>
        )}
        {state === 'error' && <MessageCard title="Search couldn’t be completed." tone="error">{error}</MessageCard>}

        {state === 'results' && visibleWorks.length > 0 && (
          <>
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">{total} saved {total === 1 ? 'match' : 'matches'}</h2>
              <span className="text-sm text-slate-500">Page {pageNumber} of {Math.max(totalPages, 1)}</span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {visibleWorks.map((work) => (
                <WorkCard key={work.work_id} work={work} onSelect={onSelectWork} />
              ))}
            </div>
            {totalPages > 1 && (
              <div className="mt-6 flex justify-center gap-3">
                <button
                  className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-40"
                  disabled={pageNumber <= 1}
                  onClick={() => onPageChange(pageNumber - 1)}
                  type="button"
                >Previous</button>
                <button
                  className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 disabled:opacity-40"
                  disabled={pageNumber >= totalPages}
                  onClick={() => onPageChange(pageNumber + 1)}
                  type="button"
                >Next</button>
              </div>
            )}
          </>
        )}

        {discoveryJob?.status === 'completed' && discoveredWorks.length > 0 && (
          <>
            <h2 className="mb-4 text-lg font-semibold text-slate-900">Found on the web</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {discoveredWorks.map((work) => (
                <WorkCard key={work.work_id} work={work} onSelect={onSelectWork} />
              ))}
            </div>
          </>
        )}

        {discoveryJob?.status === 'completed' && discoveredWorks.length === 0 && (
          <MessageCard title="No matches found on the web either.">
            Your completed search is saved in the queue.
          </MessageCard>
        )}
      </div>
    </section>
  )
}

function QueuePage({ jobs, onSelectWork, onSearch }) {
  const sortedJobs = [...jobs].sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))

  return (
    <section className="mx-auto max-w-5xl px-5 py-10 sm:px-8 sm:py-14">
      <div className="mb-8">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-violet-600">Your searches</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">Search queue</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">
          Searches stay in this browser. Completed searches remain here so you can return to their results.
        </p>
      </div>

      {sortedJobs.length === 0 ? (
        <MessageCard title="Your queue is empty.">
          Start a search and we’ll add web discovery here if the catalog has no match.
          <button className="ml-1 font-semibold text-violet-700 hover:text-violet-900" onClick={onSearch} type="button">
            Search works →
          </button>
        </MessageCard>
      ) : (
        <div className="space-y-4">
          {sortedJobs.map((job) => {
            const jobWorks = (job.results || []).map(toWorkCard)
            const statusLabel = {
              pending: 'Queued',
              processing: 'Searching',
              completed: jobWorks.length ? 'Complete' : 'Complete · no matches',
              failed: 'Could not complete',
            }[job.status] || job.status

            return (
              <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" key={job.job_id}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">{job.title}</h2>
                    <p className="mt-1 text-sm text-slate-500">{formatDate(job.created_at)}</p>
                  </div>
                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${job.status === 'completed' ? 'bg-emerald-50 text-emerald-700' : job.status === 'failed' ? 'bg-rose-50 text-rose-700' : 'bg-violet-50 text-violet-700'}`}>
                    {statusLabel}
                  </span>
                </div>
                {job.status === 'failed' && <p className="mt-3 text-sm text-rose-600">{job.error || 'Please try again.'}</p>}
                {job.status === 'completed' && jobWorks.length > 0 && (
                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    {jobWorks.map((work) => (
                      <WorkCard key={work.work_id} work={work} onSelect={onSelectWork} />
                    ))}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

function MessageCard({ title, children, tone = 'normal' }) {
  return (
    <div className={`rounded-2xl border p-5 ${tone === 'error' ? 'border-rose-200 bg-rose-50 text-rose-800' : 'border-slate-200 bg-white text-slate-600'}`}>
      <h2 className={`font-semibold ${tone === 'error' ? 'text-rose-900' : 'text-slate-900'}`}>{title}</h2>
      {children && <p className="mt-2 text-sm leading-6">{children}</p>}
    </div>
  )
}

function WorkDetailsPage({ work, loading, error, onBack }) {
  if (loading) {
    return <section className="mx-auto max-w-5xl px-5 py-12 sm:px-8"><MessageCard title="Loading work details…" /></section>
  }
  if (error || !work) {
    return (
      <section className="mx-auto max-w-5xl px-5 py-12 sm:px-8">
        <button className="mb-5 text-sm font-semibold text-violet-700" onClick={onBack} type="button">← Back to search</button>
        <MessageCard title="Couldn’t load this work." tone="error">{error}</MessageCard>
      </section>
    )
  }

  const authorText = Array.isArray(work.authors) && work.authors.length
    ? work.authors.join(', ')
    : 'Author unknown'

  return (
    <section className="mx-auto max-w-5xl px-5 py-10 sm:px-8 sm:py-14">
      <button className="mb-6 text-sm font-semibold text-violet-700 transition hover:text-violet-900" onClick={onBack} type="button">
        ← Back to search
      </button>

      <div className="grid gap-6 lg:grid-cols-[1fr_0.85fr]">
        <article className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-violet-600">Work details</p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">{work.title}</h1>
          <p className="mt-2 text-slate-500">{authorText}</p>

          <div className="mt-6 flex flex-wrap gap-2">
            {[work.type, work.status, work.release_year && String(work.release_year), work.total_chapters != null && `${work.total_chapters} chapters`]
              .filter(Boolean)
              .map((label, index) => (
                <span className="rounded-full bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-700" key={`${label}-${index}`}>
                  {label}
                </span>
              ))}
          </div>

          <div className="mt-8">
            <h2 className="text-sm font-semibold text-slate-900">About this work</h2>
            <p className="mt-3 whitespace-pre-line text-sm leading-7 text-slate-600">
              {work.description || 'No description has been added yet.'}
            </p>
          </div>

          {work.genres?.length > 0 && (
            <div className="mt-8">
              <h2 className="text-sm font-semibold text-slate-900">Genres</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {work.genres.map((genre) => (
                  <span className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs text-slate-600" key={genre}>{genre}</span>
                ))}
              </div>
            </div>
          )}
        </article>

        <aside className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-7">
          <div className="flex items-end justify-between gap-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-violet-600">Where to read</p>
              <h2 className="mt-2 text-xl font-semibold text-slate-950">Sources</h2>
            </div>
            <span className="text-xs text-slate-400">{work.sources?.length || 0} links</span>
          </div>

          {!work.sources?.length ? (
            <p className="mt-6 text-sm text-slate-500">No source links have been added yet.</p>
          ) : (
            <div className="mt-5 divide-y divide-slate-100">
              {work.sources.map((source) => {
                const domainHome = externalUrl(source.base_url)
                const workUrl = externalUrl(source.page_url)
                return (
                  <div className="grid grid-cols-[minmax(0,0.8fr)_minmax(0,1.4fr)] items-center gap-3 py-4 first:pt-0" key={source.page_url}>
                    {domainHome ? (
                      <a className="truncate text-sm font-semibold text-slate-800 hover:text-violet-700" href={domainHome} rel="noopener noreferrer" target="_blank" title={source.domain_name}>
                        {shortDomain(source)} ↗
                      </a>
                    ) : (
                      <span className="truncate text-sm font-semibold text-slate-800">{shortDomain(source)}</span>
                    )}
                    {workUrl ? (
                      <a className="truncate text-right text-xs text-violet-700 hover:text-violet-900" href={workUrl} rel="noopener noreferrer" target="_blank" title={source.page_url}>
                        {displayUrl(source.page_url)}
                      </a>
                    ) : (
                      <span className="truncate text-right text-xs text-slate-400">Invalid source URL</span>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </aside>
      </div>
    </section>
  )
}

function App() {
  const [page, setPage] = useState('home')
  const [query, setQuery] = useState('')
  const [filters, setFilters] = useState({ genre: '', type: '', status: '' })
  const [lookups, setLookups] = useState({ genres: [], types: [], statuses: [] })
  const [lookupError, setLookupError] = useState('')
  const [searchState, setSearchState] = useState('idle')
  const [searchError, setSearchError] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [pageNumber, setPageNumber] = useState(1)
  const [searchJobId, setSearchJobId] = useState(null)
  const [jobs, setJobs] = useState(readQueue)
  const [notice, setNotice] = useState('')
  const [work, setWork] = useState(null)
  const [workLoading, setWorkLoading] = useState(false)
  const [workError, setWorkError] = useState('')

  useEffect(() => {
    getLookups()
      .then(setLookups)
      .catch((error) => setLookupError(error.message))
  }, [])

  useEffect(() => {
    localStorage.setItem(QUEUE_STORAGE_KEY, JSON.stringify(jobs))
  }, [jobs])

  useEffect(() => {
    const activeJobs = jobs.filter((job) => ['pending', 'processing'].includes(job.status))
    if (activeJobs.length === 0) return undefined

    let cancelled = false
    const poll = async () => {
      const updates = await Promise.all(activeJobs.map(async (job) => {
        try {
          return { previous: job, current: await getDiscoveryJob(job.job_id) }
        } catch {
          return null
        }
      }))
      if (cancelled) return

      const newlyCompleted = updates.find((update) =>
        update && update.current.status === 'completed' && !update.previous.notified
      )
      if (newlyCompleted) {
        const found = newlyCompleted.current.results?.length || 0
        setNotice(found
          ? `Search complete — found ${found} ${found === 1 ? 'work' : 'works'}.`
          : 'Search complete — no matches found.')
      }

      setJobs((currentJobs) => currentJobs.map((job) => {
        const update = updates.find((item) => item?.current.job_id === job.job_id)
        if (!update) return job
        return {
          ...job,
          status: update.current.status,
          results: update.current.results,
          error: update.current.error,
          created_at: update.current.created_at || job.created_at,
          completed_at: update.current.completed_at,
          notified: job.notified || update.current.status === 'completed',
        }
      }))
    }

    const interval = window.setInterval(poll, 4000)
    return () => {
      cancelled = true
      window.clearInterval(interval)
    }
  }, [jobs])

  useEffect(() => {
    if (!notice) return undefined
    const timeout = window.setTimeout(() => setNotice(''), 5000)
    return () => window.clearTimeout(timeout)
  }, [notice])

  const updateFilter = (key, value) => {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  const runSearch = async (requestedPage = 1) => {
    const title = query.trim()
    if (!title) return

    setPage('search')
    setPageNumber(requestedPage)
    setSearchJobId(null)
    setSearchError('')
    setSearchResults([])
    setTotal(0)
    setSearchState('loading')

    try {
      const response = await searchWorks({
        title,
        genre: filters.genre,
        type: filters.type,
        status: filters.status,
        page: requestedPage,
      })
      const matches = response.results || []
      setSearchResults(matches)
      setTotal(response.total || 0)
      setTotalPages(response.total_pages || 1)

      if (matches.length > 0) {
        setSearchState('results')
        return
      }

      if (requestedPage > 1) {
        setSearchState('results')
        return
      }

      setSearchState('starting')
      const newJob = await createDiscoveryJob(title)
      const queuedJob = {
        job_id: newJob.job_id,
        title,
        status: newJob.status || 'pending',
        results: null,
        error: null,
        created_at: new Date().toISOString(),
        notified: false,
      }
      setJobs((current) => [queuedJob, ...current.filter((job) => job.job_id !== queuedJob.job_id)])
      setSearchJobId(queuedJob.job_id)
      setSearchState('queued')
    } catch (error) {
      setSearchError(error.message)
      setSearchState('error')
    }
  }

  const selectWork = async (workId) => {
    setPage('detail')
    setWork(null)
    setWorkError('')
    setWorkLoading(true)
    try {
      setWork(await getWorkDetails(workId))
    } catch (error) {
      setWorkError(error.message)
    } finally {
      setWorkLoading(false)
    }
  }

  const activeSearchCount = jobs.filter((job) => ['pending', 'processing'].includes(job.status)).length
  const activeSearchJob = jobs.find((job) => job.job_id === searchJobId)

  return (
    <div className="min-h-screen bg-[#f7f8fc] text-slate-900">
      <Header page={page} setPage={setPage} activeSearchCount={activeSearchCount} />

      {notice && (
        <div className="fixed right-5 top-20 z-20 max-w-sm rounded-2xl border border-emerald-200 bg-white px-5 py-4 text-sm font-medium text-emerald-800 shadow-lg" role="status">
          {notice}
          {activeSearchJob?.status === 'completed' && <button className="ml-3 font-semibold underline" onClick={() => setPage('queue')} type="button">View queue</button>}
        </div>
      )}

      <main>
        {page === 'home' && (
          <>
            <section className="mx-auto max-w-6xl px-5 pb-16 pt-16 sm:px-8 sm:pb-24 sm:pt-24">
              <div className="mx-auto max-w-3xl text-center">
                <p className="text-xs font-semibold uppercase tracking-[0.24em] text-violet-600">A clearer way to find your next read</p>
                <h1 className="mt-5 text-4xl font-semibold leading-tight tracking-tight text-slate-950 sm:text-6xl">
                  Your next story is <span className="text-violet-600">out there.</span>
                </h1>
                <p className="mx-auto mt-5 max-w-2xl text-base leading-7 text-slate-500 sm:text-lg">
                  Search a growing catalog of manga, manhwa, and manhua. If a work isn’t here yet, we’ll look across the web.
                </p>
                <div className="mx-auto mt-8 max-w-2xl rounded-2xl border border-slate-200 bg-white p-3 shadow-lg shadow-slate-200/60 sm:p-4">
                  <SearchForm
                    query={query}
                    onQueryChange={setQuery}
                    filters={filters}
                    onFilterChange={updateFilter}
                    lookups={lookups}
                    lookupError={lookupError}
                    onSubmit={() => runSearch(1)}
                    busy={searchState === 'loading' || searchState === 'starting'}
                    compact
                  />
                </div>
                <button className="mt-5 text-sm font-semibold text-slate-500 transition hover:text-violet-700" onClick={() => setPage('search')} type="button">
                  Browse search filters <span aria-hidden="true">→</span>
                </button>
              </div>
            </section>

            <section className="border-y border-slate-200 bg-white">
              <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 sm:grid-cols-[0.8fr_1.2fr] sm:px-8 sm:py-16">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-violet-600">About the project</p>
                  <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950">Discover works across the web.</h2>
                </div>
                <p className="max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">
                  Manga Finder brings work details and reading sources together in one place. Searches check the saved catalog first, then queue a web discovery when there’s no match. You can keep browsing while that search runs.
                </p>
              </div>
            </section>

            <section className="mx-auto max-w-6xl px-5 py-12 sm:px-8 sm:py-16">
              <div className="grid gap-4 sm:grid-cols-3">
                {[
                  ['01', 'Search the catalog', 'Find saved works by title, genre, type, or status.'],
                  ['02', 'Discover more', 'Queue a web search when the catalog has no match.'],
                  ['03', 'Compare sources', 'Open a source site or go directly to a work page.'],
                ].map(([number, title, copy]) => (
                  <article className="rounded-2xl border border-slate-200 bg-white p-6" key={number}>
                    <span className="text-xs font-semibold tracking-widest text-violet-600">{number}</span>
                    <h3 className="mt-4 font-semibold text-slate-900">{title}</h3>
                    <p className="mt-2 text-sm leading-6 text-slate-500">{copy}</p>
                  </article>
                ))}
              </div>
            </section>
          </>
        )}

        {page === 'search' && (
          <SearchPage
            query={query}
            onQueryChange={setQuery}
            filters={filters}
            onFilterChange={updateFilter}
            lookups={lookups}
            lookupError={lookupError}
            onSearch={() => runSearch(1)}
            state={searchState}
            error={searchError}
            results={searchResults}
            discoveryJob={activeSearchJob}
            total={total}
            pageNumber={pageNumber}
            totalPages={totalPages}
            onPageChange={runSearch}
            onSelectWork={selectWork}
          />
        )}

        {page === 'queue' && (
          <QueuePage jobs={jobs} onSelectWork={selectWork} onSearch={() => setPage('search')} />
        )}

        {page === 'detail' && (
          <WorkDetailsPage
            work={work}
            loading={workLoading}
            error={workError}
            onBack={() => setPage('search')}
          />
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-6 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>Manga Finder</span>
          <span>Discover works. Compare sources.</span>
        </div>
      </footer>
    </div>
  )
}

export default App
