import type { Recommendation, Severity } from '../types'

interface RecommendationsProps {
  recommendations: Recommendation[]
  runtimeRecommendations?: Recommendation[]
}

const SEVERITY_STYLES: Record<Severity, string> = {
  high: 'bg-red-100 text-red-800 border-red-200',
  medium: 'bg-amber-100 text-amber-800 border-amber-200',
  low: 'bg-blue-100 text-blue-800 border-blue-200',
}

function formatEvidenceValue(value: unknown): string {
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (value === null || value === undefined) return '-'
  return String(value)
}

function RecommendationCard({ rec }: { rec: Recommendation }) {
  const badgeStyle = SEVERITY_STYLES[rec.severity] ?? SEVERITY_STYLES.low
  const evidenceEntries = Object.entries(rec.evidence ?? {})

  return (
    <div className="border border-slate-200 rounded-md p-4 bg-slate-50 space-y-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`text-xs font-semibold uppercase px-2 py-0.5 rounded border ${badgeStyle}`}
        >
          {rec.severity}
        </span>
        <span className="text-xs font-mono text-slate-500">{rec.rule_id}</span>
      </div>

      <p className="text-sm font-medium text-slate-900">{rec.issue}</p>

      {evidenceEntries.length > 0 && (
        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-xs bg-white border border-slate-200 rounded p-2.5">
          {evidenceEntries.map(([key, val]) => (
            <div key={key} className="flex gap-1.5 min-w-0">
              <dt className="text-slate-500 shrink-0">{key}:</dt>
              <dd className="font-mono text-slate-800 truncate" title={formatEvidenceValue(val)}>
                {formatEvidenceValue(val)}
              </dd>
            </div>
          ))}
        </dl>
      )}

      <div className="text-sm text-slate-800">
        <span className="font-semibold">Suggestion: </span>
        {rec.suggestion}
      </div>

      <div className="text-xs text-slate-600">
        <span className="font-semibold">Trade-offs: </span>
        {rec.benefit_and_limits}
      </div>
    </div>
  )
}

export function Recommendations({
  recommendations,
  runtimeRecommendations = [],
}: RecommendationsProps) {
  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
        <h2 className="text-base font-semibold text-slate-900">Recommendations</h2>
        <span className="text-xs text-slate-500">
          Suggestions are text only. QuerySage never creates indexes.
        </span>
      </div>

      {recommendations.length === 0 ? (
        <div className="text-sm text-slate-600 bg-slate-50 border border-slate-200 rounded-md p-4">
          No bottlenecks detected by the rule engine.
        </div>
      ) : (
        <div className="space-y-3">
          {recommendations.map((rec, idx) => (
            <RecommendationCard key={`${rec.rule_id}-${idx}`} rec={rec} />
          ))}
        </div>
      )}

      {runtimeRecommendations.length > 0 && (
        <div className="pt-3 border-t border-slate-200 space-y-3">
          <h3 className="text-sm font-semibold text-slate-800">
            Found after running the query
          </h3>
          {runtimeRecommendations.map((rec, idx) => (
            <RecommendationCard key={`runtime-${rec.rule_id}-${idx}`} rec={rec} />
          ))}
        </div>
      )}
    </section>
  )
}
