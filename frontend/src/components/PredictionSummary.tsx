import type { AnalyzeResponse } from '../types'

interface PredictionSummaryProps {
  analysis: AnalyzeResponse
}

export function PredictionSummary({ analysis }: PredictionSummaryProps) {
  const nodeCount = analysis.features?.node_count ?? 0
  const predicted = Number.isFinite(analysis.predicted_time_ms)
    ? analysis.predicted_time_ms.toFixed(2)
    : '0.00'
  const totalCost = Number.isFinite(analysis.estimated_total_cost)
    ? analysis.estimated_total_cost.toLocaleString(undefined, { maximumFractionDigits: 2 })
    : '0'

  return (
    <section className="space-y-3">
      {analysis.prediction_warning && (
        <div className="bg-amber-50 border border-amber-300 text-amber-900 rounded-lg px-4 py-3 text-sm">
          <span className="font-semibold">Extrapolation warning: </span>
          {analysis.prediction_warning}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">
            Predicted Execution Time
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1 font-mono">
            ~{predicted} ms
          </div>
          <p className="text-xs text-slate-500 mt-1.5">
            {analysis.prediction_note}
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">
            Estimated Planner Cost
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1 font-mono">
            {totalCost}
          </div>
          <p className="text-xs text-slate-500 mt-1.5">
            Planner cost units (relative estimate, not milliseconds)
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">
            Plan Node Count
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1 font-mono">
            {nodeCount}
          </div>
          <p className="text-xs text-slate-500 mt-1.5">
            Query ID: <span className="font-mono">{analysis.query_id}</span>
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">
            Bottlenecks Detected
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1 font-mono">
            {analysis.bottleneck_count}
          </div>
          <p className="text-xs text-slate-500 mt-1.5">
            Rule-based findings from the EXPLAIN plan
          </p>
        </div>
      </div>
    </section>
  )
}
