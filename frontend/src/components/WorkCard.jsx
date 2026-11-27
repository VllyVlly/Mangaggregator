function authorLabel(authors) {
  if (!Array.isArray(authors) || authors.length === 0) return 'Author unknown'
  return authors.join(', ')
}

export default function WorkCard({ work, onSelect }) {
  return (
    <button
      type="button"
      onClick={() => onSelect(work.work_id)}
      className="group w-full rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-violet-200 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="truncate text-lg font-semibold text-slate-900 group-hover:text-violet-700">
            {work.title}
          </h3>
          <p className="mt-1 truncate text-sm text-slate-500">
            {authorLabel(work.authors)}
          </p>
        </div>
        <span className="shrink-0 text-lg text-slate-300 transition group-hover:text-violet-500" aria-hidden="true">
          →
        </span>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {[work.type, work.status, work.release_year && String(work.release_year)]
          .filter(Boolean)
          .map((label) => (
            <span
              className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600"
              key={label}
            >
              {label}
            </span>
          ))}
      </div>
    </button>
  )
}
