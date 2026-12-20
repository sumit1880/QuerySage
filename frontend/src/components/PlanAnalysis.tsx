import { useState } from 'react'
import type { ExplainPlanWrapper, PlanNode } from '../types'

interface PlanAnalysisProps {
  features: Record<string, number>
  plan: ExplainPlanWrapper
}

interface PlanTreeNodeProps {
  node: PlanNode
  depth: number
}

function PlanTreeNode({ node, depth }: PlanTreeNodeProps) {
  const [expanded, setExpanded] = useState(true)
  const children = Array.isArray(node.Plans) ? node.Plans : []
  const hasChildren = children.length > 0

  const relation = node['Relation Name'] ? ` on ${node['Relation Name']}` : ''
  const indexName = node['Index Name'] ? ` [${node['Index Name']}]` : ''
  const cost =
    typeof node['Total Cost'] === 'number'
      ? `cost=${node['Total Cost'].toFixed(2)}`
      : ''
  const estRows =
    typeof node['Plan Rows'] === 'number' ? `est_rows=${node['Plan Rows']}` : ''
  const actualRows =
    typeof node['Actual Rows'] === 'number'
      ? `actual_rows=${node['Actual Rows']}`
      : ''

  return (
    <div style={{ marginLeft: depth * 16 }} className="border-l border-slate-200 pl-3 py-1">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs font-mono">
        {hasChildren ? (
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="text-slate-600 hover:text-slate-900 w-4 text-left cursor-pointer"
            aria-label={expanded ? 'Collapse node' : 'Expand node'}
          >
            {expanded ? '▼' : '▶'}
          </button>
        ) : (
          <span className="text-slate-300 w-4 inline-block">•</span>
        )}
        <span className="font-semibold text-slate-900">
          {node['Node Type']}
          {relation}
          {indexName}
        </span>
        {cost && <span className="text-slate-600">{cost}</span>}
        {estRows && <span className="text-slate-600">{estRows}</span>}
        {actualRows && <span className="text-emerald-700 font-medium">{actualRows}</span>}
      </div>

      {node.Filter && (
        <div className="text-xs font-mono text-slate-500 ml-6 truncate" title={node.Filter}>
          Filter: {node.Filter}
        </div>
      )}
      {node['Index Cond'] && (
        <div className="text-xs font-mono text-slate-500 ml-6 truncate" title={node['Index Cond']}>
          Index Cond: {node['Index Cond']}
        </div>
      )}

      {hasChildren && expanded && (
        <div className="mt-1">
          {children.map((child, idx) => (
            <PlanTreeNode key={`${child['Node Type']}-${idx}`} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  )
}

const FEATURE_CARDS: { key: string; label: string }[] = [
  { key: 'seq_scan_count', label: 'Sequential Scans' },
  { key: 'index_scan_count', label: 'Index Scans' },
  { key: 'bitmap_scan_count', label: 'Bitmap Scans' },
  { key: 'join_count', label: 'Joins' },
  { key: 'sort_count', label: 'Sorts' },
  { key: 'aggregate_count', label: 'Aggregates' },
  { key: 'plan_depth', label: 'Plan Depth' },
  { key: 'plan_rows', label: 'Root Plan Rows' },
]

export function PlanAnalysis({ features, plan }: PlanAnalysisProps) {
  const rootNode = plan?.Plan

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-5">
      <div>
        <h2 className="text-base font-semibold text-slate-900">Plan Analysis</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Pre-execution structural features and PostgreSQL EXPLAIN node tree.
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {FEATURE_CARDS.map((card) => (
          <div
            key={card.key}
            className="bg-slate-50 border border-slate-200 rounded-md px-3 py-2.5"
          >
            <div className="text-xs text-slate-500">{card.label}</div>
            <div className="text-lg font-semibold text-slate-900 font-mono mt-0.5">
              {features?.[card.key] ?? 0}
            </div>
          </div>
        ))}
      </div>

      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
          Execution Plan Tree
        </h3>
        {rootNode ? (
          <div className="bg-slate-50 border border-slate-200 rounded-md p-3 overflow-x-auto">
            <PlanTreeNode node={rootNode} depth={0} />
          </div>
        ) : (
          <p className="text-sm text-slate-500">No plan tree available.</p>
        )}
      </div>
    </section>
  )
}
