export interface HealthResponse {
  status: string
  database: string
  model: string
}

export interface ExampleVariant {
  index: number
  sql: string
}

export interface ExampleItem {
  id: string
  name: string
  category: string
  description: string
  variants: ExampleVariant[]
}

export type Severity = 'low' | 'medium' | 'high'

export interface Recommendation {
  rule_id: string
  severity: Severity
  issue: string
  evidence: Record<string, unknown>
  suggestion: string
  benefit_and_limits: string
}

export interface PlanNode {
  'Node Type': string
  'Relation Name'?: string
  Alias?: string
  'Index Name'?: string
  'Startup Cost'?: number
  'Total Cost'?: number
  'Plan Rows'?: number
  'Plan Width'?: number
  'Actual Rows'?: number
  'Actual Loops'?: number
  'Parent Relationship'?: string
  'Join Type'?: string
  Filter?: string
  'Index Cond'?: string
  'Hash Cond'?: string
  'Sort Key'?: string[]
  Plans?: PlanNode[]
  [key: string]: unknown
}

export interface ExplainPlanWrapper {
  Plan?: PlanNode
  'Planning Time'?: number
  'Execution Time'?: number
  [key: string]: unknown
}

export interface AnalyzeResponse {
  query_id: string
  sql: string
  predicted_time_ms: number
  estimated_total_cost: number
  features: Record<string, number>
  plan: ExplainPlanWrapper
  recommendations: Recommendation[]
  bottleneck_count: number
  prediction_warning: string | null
  prediction_note: string
}

export interface BenchmarkResponse extends AnalyzeResponse {
  actual_time_ms: number
  run_times_ms: number[]
  warmup_time_ms: number
  prediction_error_ms: number
  abs_error_ms: number
  error_pct: number
  ratio: number
  planning_time_ms: number | null
  actual_rows: number | null
  shared_hit_blocks: number | null
  shared_read_blocks: number | null
  actual_plan: ExplainPlanWrapper
  runtime_recommendations: Recommendation[]
}

export interface OverallMetrics {
  mae_ms: number
  rmse_ms: number
  r2_ms: number
  r2_log: number
  medape_pct: number
  within_2x: number
}

export interface CvModelResult {
  overall: OverallMetrics
  fold_mae_ms_mean: number
  fold_mae_ms_std: number
  fold_r2_log_mean: number
  fold_r2_log_std: number
}

export interface PerTemplateResult {
  template_id: string
  rows: number
  mae_ms: number
  medape_pct: number
  actual_median_ms: number
}

export interface FeatureImportance {
  feature: string
  importance: number
}

export interface HoldoutSummary {
  medape_pct: number
  within_2x: number
}

export interface HoldoutQueryResult {
  label: string
  sql: string
  root_node: string
  estimated_total_cost: number
  rf_predicted_ms: number
  actual_ms: number
  rf_ratio: number
  baseline_predicted_ms: number
  baseline_ratio: number
  run_times_ms: number[]
}

export interface HoldoutResults {
  timestamp_utc: string
  count: number
  rf_summary: HoldoutSummary
  baseline_summary: HoldoutSummary
  queries: HoldoutQueryResult[]
}

export interface ModelMetricsResponse {
  timestamp_utc: string
  algorithm: string
  config: {
    n_estimators: number
    random_state: number
    min_samples_leaf: number
    target: string
    cv: string
  }
  dataset: {
    rows: number
    states: string[]
    templates: number
    noise_median_relative_spread: number
    training_total_cost_range?: {
      min: number
      max: number
    }
  }
  group_kfold_results: {
    random_forest: CvModelResult
    linear_cost_baseline: CvModelResult
    median_baseline: CvModelResult
  }
  leaky_shuffled_kfold_not_used_for_reporting?: CvModelResult
  per_template_rf: PerTemplateResult[]
  worst_5_templates_by_mae: PerTemplateResult[]
  feature_importances: FeatureImportance[]
  holdout?: HoldoutResults
}
