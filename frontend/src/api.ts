import type {
  AnalyzeResponse,
  BenchmarkResponse,
  ExampleItem,
  HealthResponse,
  ModelMetricsResponse,
} from './types'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export class ApiError extends Error {
  code: string
  status: number

  constructor(code: string, message: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

export function formatApiError(err: unknown): string {
  if (err instanceof ApiError) {
    switch (err.code) {
      case 'invalid_sql':
        return err.message || 'The SQL query is not valid for read-only analysis.'
      case 'query_timeout':
        return 'Query timed out before completing execution.'
      case 'too_expensive':
        return err.message || 'Estimated plan cost exceeds the safe benchmark limit.'
      case 'benchmark_busy':
        return 'Another benchmark is currently running. Please wait a moment and try again.'
      case 'database_unavailable':
        return 'PostgreSQL database is unreachable. Verify that the database is running.'
      case 'model_unavailable':
        return 'Prediction model artifact or metrics are unavailable on the backend.'
      case 'internal_error':
        return 'An unexpected server error occurred while processing the request.'
      case 'network_error':
        return 'Cannot reach the QuerySage backend. Verify that the API server is running.'
      default:
        return err.message || 'Request failed.'
    }
  }
  if (err instanceof Error) {
    return err.message
  }
  return 'An unexpected error occurred.'
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, init)
  } catch {
    throw new ApiError(
      'network_error',
      'Cannot reach the QuerySage backend.',
      0,
    )
  }

  let data: unknown = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    if (
      data &&
      typeof data === 'object' &&
      'error' in data &&
      data.error &&
      typeof data.error === 'object'
    ) {
      const errObj = data.error as { code?: unknown; message?: unknown }
      throw new ApiError(
        typeof errObj.code === 'string' ? errObj.code : 'api_error',
        typeof errObj.message === 'string' ? errObj.message : `Request failed (HTTP ${response.status}).`,
        response.status,
      )
    }
    if (response.status === 422) {
      throw new ApiError(
        'invalid_sql',
        'SQL query must be between 1 and 5000 characters.',
        422,
      )
    }
    throw new ApiError('internal_error', `Request failed (HTTP ${response.status}).`, response.status)
  }

  return data as T
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health')
}

export function getExamples(): Promise<ExampleItem[]> {
  return requestJson<ExampleItem[]>('/examples')
}

export function getModelMetrics(): Promise<ModelMetricsResponse> {
  return requestJson<ModelMetricsResponse>('/model/metrics')
}

export function analyzeQuery(sql: string): Promise<AnalyzeResponse> {
  return requestJson<AnalyzeResponse>('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sql }),
  })
}

export function benchmarkQuery(sql: string): Promise<BenchmarkResponse> {
  return requestJson<BenchmarkResponse>('/benchmark', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sql }),
  })
}
