export type Intent = "disease" | "price" | "scheme" | "weather" | "general";
export type EntityLabel =
  | "CROP"
  | "DISEASE"
  | "SYMPTOM"
  | "PLANT_PART"
  | "PESTICIDE"
  | "FERTILIZER"
  | "LOCATION";
export type EmbeddingModel = "word2vec" | "fasttext";
export type LmName = "unigram" | "bigram" | "trigram" | "muril" | "indicbert";
export type NerModel = "crf" | "muril";
export type IntentModel = "tfidf_lr" | "muril";
export type RetrievalMethod = "tfidf" | "embedding" | "transformer";
export type SchemeCategory =
  | "income_support"
  | "insurance"
  | "credit"
  | "energy"
  | "soil"
  | "irrigation";
export type SummaryMethod = "extractive" | "abstractive";

export interface SourceRef {
  name: string;
  title?: string | null;
  url?: string | null;
  doc_id?: string | null;
}

export interface Entity {
  text: string;
  label: EntityLabel;
  start: number;
  end: number;
  score: number;
}

export interface Hit {
  doc_id: string;
  rank: number;
  score: number;
  title: string;
  snippet: string;
  category: Intent;
  source: SourceRef;
}

export interface HealthResponse {
  status: string;
  version: string;
  use_mock: boolean;
  mock_modules: Record<string, boolean>;
  time: string;
}

export interface CorpusStatsRequest {
  category?: Intent | null;
  source?: string | null;
  top_n?: number;
  remove_stopwords?: boolean;
  ngram?: 2 | 3;
}

export interface CorpusAnalyzeRequest {
  filename: string;
  text: string;
  top_n?: number;
  remove_stopwords?: boolean;
  ngram?: 2 | 3;
}

export interface FreqItem {
  item: string;
  count: number;
}

export interface WordFrequencyItem {
  rank: number;
  item: string;
  count: number;
}

export interface ZipfPoint {
  rank: number;
  freq: number;
}

export interface HistBin {
  lower: number;
  upper?: number | null;
  count: number;
}

export interface LengthBin extends HistBin {
  share: number;
}

export interface LengthSummary {
  mean: number;
  median: number;
  p90: number;
  min: number;
  max: number;
}

export interface CoveragePoint {
  target: number;
  types: number;
  tokens: number;
  share: number;
}

export interface ScriptShare {
  devanagari: number;
  latin: number;
  numeric: number;
}

export interface CorpusStatsResponse {
  schema_version: number;
  num_docs: number;
  num_sentences: number;
  num_tokens: number;
  vocab_size: number;
  hapax_count: number;
  type_token_ratio: number;
  avg_doc_len_tokens: number;
  avg_sentence_len_tokens: number;
  category_counts: Record<string, number>;
  source_counts: Record<string, number>;
  top_tokens: FreqItem[];
  ngram: number;
  top_ngrams: FreqItem[];
  zipf: ZipfPoint[];
  word_frequency: WordFrequencyItem[];
  coverage_curve: CoveragePoint[];
  doc_length_histogram: HistBin[];
  sentence_length_distribution: LengthBin[];
  sentence_length_summary: LengthSummary | null;
  word_length_distribution: LengthBin[];
  word_length_summary: LengthSummary | null;
  script_share: ScriptShare;
  token_script_share: ScriptShare;
  english_or_codemixed_pct: number;
  numeric_token_pct: number;
  top_units: FreqItem[];
  top_chemicals: FreqItem[];
  code_mixed_examples: string[];
  generated_at?: string | null;
  mock: boolean;
}

export interface NeighborsRequest {
  word: string;
  model?: EmbeddingModel;
  top_k?: number;
}

export type ProjectionMethod = "pca" | "tsne";
export type WordCategory = "crop" | "disease" | "pesticide" | "other";

export interface EmbeddingCorpusInfo {
  num_docs: number;
  num_sentences: number;
  num_tokens: number;
  vocab_size: number;
  small_corpus: boolean;
  warning?: string | null;
}

export interface Neighbor {
  word: string;
  score: number;
  category: WordCategory;
}

export interface NeighborsResponse {
  word: string;
  model: EmbeddingModel;
  in_vocab: boolean;
  subword_fallback: boolean;
  neighbors: Neighbor[];
  corpus?: EmbeddingCorpusInfo | null;
  mock: boolean;
}

export interface AnalogyRequest {
  positive: string[];
  negative?: string[];
  model?: EmbeddingModel;
  top_k?: number;
}

export interface AnalogyResponse {
  positive: string[];
  negative: string[];
  model: EmbeddingModel;
  in_vocab: boolean;
  subword_fallback: boolean;
  results: Neighbor[];
  note?: string | null;
  corpus?: EmbeddingCorpusInfo | null;
  mock: boolean;
}

export interface ProjectRequest {
  model?: EmbeddingModel;
  method?: ProjectionMethod;
  words?: string[];
  top_n?: number;
}

export interface ProjectPoint {
  word: string;
  x: number;
  y: number;
  category: WordCategory;
  in_vocab: boolean;
}

export interface ProjectResponse {
  model: EmbeddingModel;
  method: ProjectionMethod;
  points: ProjectPoint[];
  explained_variance: number[];
  categories: Record<string, number>;
  skipped_words: string[];
  note?: string | null;
  corpus?: EmbeddingCorpusInfo | null;
  mock: boolean;
}

export interface CompareRequest {
  word: string;
  top_k?: number;
}

export interface CompareModelResult {
  model: EmbeddingModel;
  in_vocab: boolean;
  subword_fallback: boolean;
  neighbors: Neighbor[];
}

export interface CompareResponse {
  word: string;
  models: CompareModelResult[];
  overlap: string[];
  overlap_pct: number;
  same_top: boolean;
  note?: string | null;
  corpus?: EmbeddingCorpusInfo | null;
  mock: boolean;
}

export interface PerplexityRequest {
  text: string;
  models?: LmName[];
}

export interface TokenScore {
  token: string;
  log_prob: number;
}

export interface LMResult {
  model: LmName;
  metric: "perplexity" | "pseudo_perplexity";
  perplexity: number;
  avg_log_prob: number;
  num_tokens: number;
  token_scores: TokenScore[];
}

export interface PerplexityResponse {
  text: string;
  results: LMResult[];
  mock: boolean;
}

export interface NerRequest {
  text: string;
  model?: NerModel;
}

export interface NerResponse {
  text: string;
  model: NerModel;
  tokens: string[];
  tags: string[];
  entities: Entity[];
  mock: boolean;
}

export interface IntentRequest {
  text: string;
  model?: IntentModel;
}

export interface IntentResponse {
  text: string;
  model: IntentModel;
  intent: Intent;
  confidence: number;
  scores: Record<string, number>;
  matched_keywords: string[];
  mock: boolean;
}

export interface RetrievalRequest {
  query: string;
  method?: RetrievalMethod;
  top_k?: number;
  category?: Intent | null;
}

export interface RetrievalResponse {
  query: string;
  normalized_query: string;
  method: RetrievalMethod;
  results: Hit[];
  latency_ms: number;
  mock: boolean;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  message: string;
  session_id?: string | null;
  history?: ChatTurn[];
}

export interface TraceStep {
  step: string;
  summary: string;
  latency_ms: number;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  intent: Intent;
  intent_confidence: number;
  entities: Entity[];
  sources: SourceRef[];
  retrieved: Hit[];
  follow_ups: string[];
  disclaimer: string;
  trace: TraceStep[];
  mock: boolean;
}

export interface MandiPriceRequest {
  crop: string;
  market?: string | null;
  state?: string | null;
  days?: number;
}

export interface PricePoint {
  date: string;
  min_price: number;
  max_price: number;
  modal_price: number;
}

export interface MandiPriceResponse {
  crop: string;
  crop_hi: string;
  market: string;
  state: string;
  unit: string;
  latest: PricePoint;
  series: PricePoint[];
  trend: "up" | "down" | "stable";
  change_pct: number;
  advisory_hi: string;
  source: SourceRef;
  mock: boolean;
}

export interface SchemesSearchRequest {
  query: string;
  category?: SchemeCategory | null;
  top_k?: number;
}

export interface Scheme {
  id: string;
  name_hi: string;
  name_en: string;
  ministry_hi: string;
  category: SchemeCategory;
  benefit_hi: string;
  eligibility_hi: string[];
  documents_hi: string[];
  how_to_apply_hi: string;
  url?: string | null;
  score: number;
}

export interface SchemesSearchResponse {
  query: string;
  results: Scheme[];
  mock: boolean;
}

export interface SummarizeRequest {
  text: string;
  max_sentences?: number;
  method?: SummaryMethod;
}

export interface SentenceScore {
  index: number;
  text: string;
  score: number;
  selected: boolean;
}

export interface SummarizeResponse {
  summary: string;
  method: SummaryMethod;
  sentences: SentenceScore[];
  num_sentences_in: number;
  num_sentences_out: number;
  compression_ratio: number;
  note?: string | null;
  mock: boolean;
}

export interface EvaluationRequest {
  include_examples?: boolean;
}

export interface EvalDataset {
  key: string;
  label_hi: string;
  label_en: string;
  num_examples: number;
}

export interface EvalMetric {
  task: string;
  name_hi: string;
  name_en: string;
  value: number;
  baseline?: number | null;
  unit: string;
  higher_is_better: boolean;
  note_hi?: string | null;
  note_en?: string | null;
}

export interface ConfusionMatrix {
  labels: string[];
  matrix: number[][];
}

export interface ErrorExample {
  task: string;
  input: string;
  expected: string;
  predicted: string;
  note_hi: string;
  note_en: string;
}

export interface EvaluationResponse {
  generated_at: string;
  datasets: EvalDataset[];
  metrics: EvalMetric[];
  confusion: ConfusionMatrix;
  error_examples: ErrorExample[];
  summary_hi: string;
  summary_en: string;
  mock: boolean;
}
