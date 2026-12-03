import type {
  AnalogyRequest,
  AnalogyResponse,
  ChatRequest,
  ChatResponse,
  CompareRequest,
  CompareResponse,
  CorpusAnalyzeRequest,
  CorpusStatsRequest,
  CorpusStatsResponse,
  EvaluationRequest,
  EvaluationResponse,
  HealthResponse,
  IntentRequest,
  IntentResponse,
  MandiPriceRequest,
  MandiPriceResponse,
  NerRequest,
  NerResponse,
  NeighborsRequest,
  NeighborsResponse,
  PerplexityRequest,
  PerplexityResponse,
  ProjectRequest,
  ProjectResponse,
  RetrievalRequest,
  RetrievalResponse,
  SchemesSearchRequest,
  SchemesSearchResponse,
  SummarizeRequest,
  SummarizeResponse,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") || "/api/v1";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function messageFrom(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => (typeof item === "object" && item && "msg" in item ? String(item.msg) : String(item)))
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

export const lmPerplexity = (body: PerplexityRequest) =>
  request<PerplexityResponse, PerplexityRequest>("/lm/perplexity", { body });

export const nerPredict = (body: NerRequest) =>
  request<NerResponse, NerRequest>("/ner/predict", { body });

export const intentPredict = (body: IntentRequest) =>
  request<IntentResponse, IntentRequest>("/intent/predict", { body });

export const retrievalSearch = (body: RetrievalRequest) =>
  request<RetrievalResponse, RetrievalRequest>("/retrieval/search", { body });

export const chatReply = (body: ChatRequest) =>
  request<ChatResponse, ChatRequest>("/chat", { body });

export const mandiPrice = (body: MandiPriceRequest) =>
  request<MandiPriceResponse, MandiPriceRequest>("/mandi/price", { body });

export const schemesSearch = (body: SchemesSearchRequest) =>
  request<SchemesSearchResponse, SchemesSearchRequest>("/schemes/search", { body });

export const summarizeText = (body: SummarizeRequest) =>
  request<SummarizeResponse, SummarizeRequest>("/summarize", { body });

export const evaluationSummary = (body: EvaluationRequest = {}) =>
  request<EvaluationResponse, EvaluationRequest>("/evaluation/summary", { body });
