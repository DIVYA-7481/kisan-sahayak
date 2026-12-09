import type {
  AnalogyRequest,
  AnalogyResponse,
  AnnotationsResponse,
  ChatRequest,
  ChatResponse,
  CompareRequest,
  CompareResponse,
  CorpusAnalyzeRequest,
  CorpusStatsRequest,
  CorpusStatsResponse,
  EvaluationRequest,
  EvaluationResponse,
  GenerateRequest,
  GenerateResponse,
  HealthResponse,
  IntentMetricsResponse,
  IntentRequest,
  IntentResponse,
  MandiOptionsResponse,
  MandiPriceRequest,
  MandiPriceResponse,
  NerCompareResponse,
  NerMetricsResponse,
  NerRequest,
  NerResponse,
  NeighborsRequest,
  NeighborsResponse,
  PerplexityRequest,
  PerplexityResponse,
  ProjectRequest,
  ProjectResponse,
  RetrievalMetricsResponse,
  RetrievalRequest,
  RetrievalResponse,
  SaveAnnotationsRequest,
  SaveAnnotationsResponse,
  SchemesSearchRequest,
  SchemesSearchResponse,
  ScoreRequest,
  ScoreResponse,
  SentencesRequest,
  SentencesResponse,
  SummarizeRequest,
  SummarizeResponse,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") || "/api/v1";

/**
 * Every non-validation error body is `{detail: {code, message, ...}}`; request validation errors (422) keep
 * FastAPI's `{detail: [{loc, msg, type}]}` list and get `code = "VALIDATION_ERROR"` here.
 */
export class ApiError extends Error {
  status: number;
  code: string;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.code = codeFrom(detail, status);
  }
}

function codeFrom(detail: unknown, status: number): string {
  if (detail && typeof detail === "object" && !Array.isArray(detail) && "code" in detail) {
    return String((detail as { code: unknown }).code);
  }
  if (Array.isArray(detail)) return "VALIDATION_ERROR";
  return `HTTP_${status}`;
}

function messageFrom(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // "message: Value error, must contain at least one letter or digit" instead of a bare message
    return detail
      .map((item) => {
        if (!item || typeof item !== "object" || !("msg" in item)) return String(item);
        const loc = "loc" in item && Array.isArray(item.loc) ? item.loc.filter((p: unknown) => p !== "body").join(".") : "";
        return loc ? `${loc}: ${String(item.msg)}` : String(item.msg);
      })
      .join("; ");
  }
  if (detail && typeof detail === "object" && "message" in detail) {
    return String(detail.message);
  }
  return `HTTP ${status}`;
}

async function request<TResponse, TBody extends object = Record<string, never>>(
  path: string,
  options: { method?: "GET" | "POST"; body?: TBody; signal?: AbortSignal } = {},
): Promise<TResponse> {
  const { method = "POST", body, signal } = options;
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });

  const raw = await response.text();
  let data: unknown = null;
  try {
    data = raw ? JSON.parse(raw) : null;
  } catch {
    data = raw;
  }

  if (!response.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data ? (data as { detail: unknown }).detail : data;
    throw new ApiError(messageFrom(detail, response.status), response.status, detail);
  }

  return data as TResponse;
}

export const apiBase = BASE;

export const getHealth = () => request<HealthResponse>("/health", { method: "GET" });

export const corpusStats = (body: CorpusStatsRequest = {}) =>
  request<CorpusStatsResponse, CorpusStatsRequest>("/corpus/stats", { body });

export const corpusAnalyze = (body: CorpusAnalyzeRequest) =>
  request<CorpusStatsResponse, CorpusAnalyzeRequest>("/corpus/analyze", { body });

export const embeddingNeighbors = (body: NeighborsRequest) =>
  request<NeighborsResponse, NeighborsRequest>("/embeddings/neighbors", { body });

export const embeddingAnalogy = (body: AnalogyRequest) =>
  request<AnalogyResponse, AnalogyRequest>("/embeddings/analogy", { body });

export const embeddingProject = (body: ProjectRequest) =>
  request<ProjectResponse, ProjectRequest>("/embeddings/project", { body });

export const embeddingCompare = (body: CompareRequest) =>
  request<CompareResponse, CompareRequest>("/embeddings/compare", { body });

export const lmPerplexity = (body: PerplexityRequest = {}) =>
  request<PerplexityResponse, PerplexityRequest>("/lm/perplexity", { body });

export const lmGenerate = (body: GenerateRequest) =>
  request<GenerateResponse, GenerateRequest>("/lm/generate", { body });

export const lmScore = (body: ScoreRequest) =>
  request<ScoreResponse, ScoreRequest>("/lm/score", { body });

export const nerPredict = (body: NerRequest) =>
  request<NerResponse, NerRequest>("/ner/predict", { body });

export const nerCompare = (body: { text: string }) =>
  request<NerCompareResponse, { text: string }>("/ner/compare", { body });

export const nerMetrics = () => request<NerMetricsResponse, object>("/ner/metrics", { body: {} });

export const nerSentences = (body: SentencesRequest = {}) =>
  request<SentencesResponse, SentencesRequest>("/ner/sentences", { body });

export const nerAnnotations = () => request<AnnotationsResponse, object>("/ner/annotations", { body: {} });

export const nerSaveAnnotations = (body: SaveAnnotationsRequest) =>
  request<SaveAnnotationsResponse, SaveAnnotationsRequest>("/ner/annotations/save", { body });

export const intentPredict = (body: IntentRequest) =>
  request<IntentResponse, IntentRequest>("/intent/predict", { body });

export const intentMetrics = () => request<IntentMetricsResponse, object>("/intent/metrics", { body: {} });

export const retrievalSearch = (body: RetrievalRequest) =>
  request<RetrievalResponse, RetrievalRequest>("/retrieval/search", { body });

export const retrievalMetrics = () =>
  request<RetrievalMetricsResponse, object>("/retrieval/metrics", { body: {} });

export const chatReply = (body: ChatRequest) =>
  request<ChatResponse, ChatRequest>("/chat", { body });

export const mandiPrice = (body: MandiPriceRequest) =>
  request<MandiPriceResponse, MandiPriceRequest>("/mandi/price", { body });

export const mandiOptions = () =>
  request<MandiOptionsResponse>("/mandi/options", { method: "GET" });

export const schemesSearch = (body: SchemesSearchRequest) =>
  request<SchemesSearchResponse, SchemesSearchRequest>("/schemes/search", { body });

export const summarizeText = (body: SummarizeRequest) =>
  request<SummarizeResponse, SummarizeRequest>("/summarize", { body });

export const evaluationSummary = (body: EvaluationRequest = {}) =>
  request<EvaluationResponse, EvaluationRequest>("/evaluation/summary", { body });
