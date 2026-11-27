export default function SearchForm({
  query,
  onQueryChange,
  filters,
  onFilterChange,
  lookups,
  onSubmit,
  busy = false,
  compact = false,
}) {
  const inputClass = 'min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-violet-400 focus:ring-4 focus:ring-violet-100'
  const selectClass = 'rounded-xl border border-slate-200 bg-white px-3 py-3 text-sm text-slate-700 outline-none focus:border-violet-400 focus:ring-4 focus:ring-violet-100'

  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="sr-only" htmlFor="work-search">Search works</label>
        <input
          id="work-search"
          className={inputClass}
          type="search"
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder="Search by title..."
          maxLength={200}
          required
        />
        <button
          className="rounded-xl bg-violet-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-wait disabled:opacity-60"
          type="submit"
          disabled={busy}
        >
          {busy ? 'Searching…' : 'Search'}
        </button>
      </div>

      {!compact && (
        <div className="grid gap-2 sm:grid-cols-3">
          <label className="sr-only" htmlFor="genre-filter">Genre</label>
          <select
            id="genre-filter"
            className={selectClass}
            value={filters.genre}
            onChange={(event) => onFilterChange('genre', event.target.value)}
          >
            <option value="">All genres</option>
            {lookups.genres.map((genre) => <option key={genre}>{genre}</option>)}
          </select>

          <label className="sr-only" htmlFor="type-filter">Type</label>
          <select
            id="type-filter"
            className={selectClass}
            value={filters.type}
            onChange={(event) => onFilterChange('type', event.target.value)}
          >
            <option value="">All types</option>
            {lookups.types.map((type) => <option key={type}>{type}</option>)}
          </select>

          <label className="sr-only" htmlFor="status-filter">Status</label>
          <select
            id="status-filter"
            className={selectClass}
            value={filters.status}
            onChange={(event) => onFilterChange('status', event.target.value)}
          >
            <option value="">All statuses</option>
            {lookups.statuses.map((status) => <option key={status}>{status}</option>)}
          </select>
        </div>
      )}
    </form>
  )
}
