import type { ExampleItem } from '../types'

interface QueryEditorProps {
  sql: string
  onSqlChange: (next: string) => void
  onAnalyze: () => void
  analyzing: boolean
  examples: ExampleItem[]
  examplesLoading: boolean
}

const MAX_LEN = 5000

export function QueryEditor({
  sql,
  onSqlChange,
  onAnalyze,
  analyzing,
  examples,
  examplesLoading,
}: QueryEditorProps) {
  const categories = Array.from(new Set(examples.map((item) => item.category)))
  const charCount = sql.length
  const overLimit = charCount > MAX_LEN

  function handleExampleSelect(value: string) {
    if (!value) return
    const [tid, idxStr] = value.split('::')
    const idx = Number(idxStr)
    const found = examples.find((item) => item.id === tid)
    const variant = found?.variants?.find((v) => v.index === idx)
    if (variant?.sql) {
      onSqlChange(variant.sql)
    }
  }

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 mb-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">SQL Query</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Examples come from the training workload, so their predictions are optimistic. See the hold-out results under Model information.
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <label htmlFor="example-select" className="text-xs font-medium text-slate-600">
            Example:
          </label>
          <select
            id="example-select"
            value=""
            disabled={examplesLoading || examples.length === 0}
            onChange={(e) => handleExampleSelect(e.target.value)}
            className="text-xs border border-slate-300 rounded-md px-2.5 py-1.5 bg-white text-slate-800 max-w-xs md:max-w-sm disabled:opacity-50"
          >
            <option value="">
              {examplesLoading ? 'Loading examples...' : 'Select a catalog query...'}
            </option>
            {categories.map((cat) => (
              <optgroup key={cat} label={cat}>
                {examples
                  .filter((item) => item.category === cat)
                  .flatMap((item) =>
                    (item.variants ?? []).map((v) => (
                      <option key={`${item.id}::${v.index}`} value={`${item.id}::${v.index}`}>
                        {item.id} ({item.name}) - v{v.index}
                      </option>
                    )),
                  )}
              </optgroup>
            ))}
          </select>
        </div>
      </div>

      <textarea
        value={sql}
        onChange={(e) => onSqlChange(e.target.value)}
        rows={6}
        spellCheck={false}
        placeholder="Enter a read-only PostgreSQL SELECT query..."
        className="w-full font-mono text-sm bg-slate-50 border border-slate-300 rounded-md p-3 text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-400"
      />

      <div className="flex items-center justify-between mt-3">
        <span
          className={`text-xs font-mono ${
            overLimit ? 'text-red-600 font-semibold' : 'text-slate-500'
          }`}
        >
          {charCount} / {MAX_LEN} chars
        </span>

        <button
          type="button"
          onClick={onAnalyze}
          disabled={analyzing || sql.trim().length === 0 || overLimit}
          className="px-4 py-2 text-sm font-medium rounded-md bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          {analyzing ? 'Analyzing...' : 'Analyze'}
        </button>
      </div>
    </section>
  )
}
