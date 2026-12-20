import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ModelMetricsResponse } from '../types'

interface ModelInfoProps {
  metrics: ModelMetricsResponse | null
  loading: boolean
}

export function ModelInfo({ metrics, loading }: ModelInfoProps) {
  if (loading) {
    return (
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Model Information</h2>
        <p className="text-sm text-slate-500 mt-2">Loading model metrics...</p>
      </section>
    )
  }

  if (!metrics) {
    return (
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Model Information</h2>
        <p className="text-sm text-slate-500 mt-2">Model metrics are currently unavailable.</p>
      </section>
    )
  }

  const cvRows = [
    { label: 'Random Forest', data: metrics.group_kfold_results.random_forest },
    { label: 'Linear Cost Baseline', data: metrics.group_kfold_results.linear_cost_baseline },
    { label: 'Median Baseline', data: metrics.group_kfold_results.median_baseline },
  ]

  const topImportances = (metrics.feature_importances ?? []).slice(0, 10)
  const leaky = metrics.leaky_shuffled_kfold_not_used_for_reporting

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Model Information</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {metrics.algorithm} ({metrics.config.n_estimators} trees, min_samples_leaf=
            {metrics.config.min_samples_leaf}, target={metrics.config.target}) evaluated with{' '}
            {metrics.config.cv}.
          </p>
        </div>

        <div className="text-xs font-mono bg-slate-50 border border-slate-200 rounded px-3 py-1.5 text-slate-700">
          {metrics.dataset.rows} rows · {metrics.dataset.templates} templates ·{' '}
          {metrics.dataset.states.length} index states ({metrics.dataset.states.join(', ')})
        </div>
      </div>

      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
          Grouped Cross-Validation (5-Fold GroupKFold by template_id)
        </h3>
        <div className="overflow-x-auto border border-slate-200 rounded-md">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="py-2 px-3 font-semibold">Model</th>
                <th className="py-2 px-3 font-semibold">MAE (ms)</th>
                <th className="py-2 px-3 font-semibold">RMSE (ms)</th>
                <th className="py-2 px-3 font-semibold">R2 (log)</th>
                <th className="py-2 px-3 font-semibold">MedAPE (%)</th>
                <th className="py-2 px-3 font-semibold">Within 2x</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 font-mono">
              {cvRows.map((row) => (
                <tr key={row.label} className="bg-white">
                  <td className="py-2 px-3 font-sans font-medium text-slate-900">
                    {row.label}
                  </td>
                  <td className="py-2 px-3">{row.data.overall.mae_ms.toFixed(3)}</td>
                  <td className="py-2 px-3">{row.data.overall.rmse_ms.toFixed(3)}</td>
                  <td className="py-2 px-3">{row.data.overall.r2_log.toFixed(4)}</td>
                  <td className="py-2 px-3">{row.data.overall.medape_pct.toFixed(2)}%</td>
                  <td className="py-2 px-3">{(row.data.overall.within_2x * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {leaky && (
          <p className="text-xs text-slate-500 mt-1.5">
            Reference only (not used for reporting) — shuffled 5-fold CV leaks variants across splits: MAE={leaky.overall.mae_ms.toFixed(3)} ms, R2 (log)={leaky.overall.r2_log.toFixed(4)}, within 2x={(leaky.overall.within_2x * 100).toFixed(1)}%.
          </p>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
            Feature Importances (Top 10)
          </h3>
          <div className="bg-slate-50 border border-slate-200 rounded-md p-3 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topImportances}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 28, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="feature" type="category" width={120} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [Number(v).toFixed(4), 'Importance']} />
                <Bar dataKey="importance" fill="#334155" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {metrics.holdout && (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Hold-Out Evaluation ({metrics.holdout.count} Non-Catalog Queries)
              </h3>
              <span className="text-xs font-mono text-slate-700">
                RF MedAPE={metrics.holdout.rf_summary.medape_pct.toFixed(2)}% (within 2x:{' '}
                {(metrics.holdout.rf_summary.within_2x * 100).toFixed(0)}%) · Baseline MedAPE=
                {metrics.holdout.baseline_summary.medape_pct.toFixed(2)}% (within 2x:{' '}
                {(metrics.holdout.baseline_summary.within_2x * 100).toFixed(0)}%)
              </span>
            </div>
            <div className="overflow-x-auto border border-slate-200 rounded-md max-h-72 overflow-y-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-600 border-b border-slate-200 sticky top-0">
                  <tr>
                    <th className="py-2 px-2.5 font-semibold">Query</th>
                    <th className="py-2 px-2.5 font-semibold">Pred (ms)</th>
                    <th className="py-2 px-2.5 font-semibold">Actual (ms)</th>
                    <th className="py-2 px-2.5 font-semibold">Ratio</th>
                    <th className="py-2 px-2.5 font-semibold">Root</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 font-mono">
                  {metrics.holdout.queries.map((q) => (
                    <tr key={q.label} className="bg-white">
                      <td className="py-1.5 px-2.5 font-sans text-slate-900">{q.label}</td>
                      <td className="py-1.5 px-2.5">{q.rf_predicted_ms.toFixed(2)}</td>
                      <td className="py-1.5 px-2.5">{q.actual_ms.toFixed(2)}</td>
                      <td className="py-1.5 px-2.5">{q.rf_ratio.toFixed(3)}</td>
                      <td className="py-1.5 px-2.5 font-sans text-slate-600">{q.root_node}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <div className="bg-slate-50 border border-slate-200 rounded-md p-3.5 text-xs text-slate-600 space-y-1">
        <div className="font-semibold text-slate-800">Limitations</div>
        <p>
          Trained solely on this single e-commerce PostgreSQL schema and hardware profile. Predictions are statistical estimates rather than execution guarantees, and the model tends to under-predict certain unseen join and aggregation shapes (such as LEFT JOIN with HAVING and nested aggregates).
        </p>
      </div>
    </section>
  )
}
