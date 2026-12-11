export type Intent = "disease" | "price" | "scheme" | "weather" | "general";
export type EntityLabel =
  | "CROP"
  | "DISEASE"
  | "SYMPTOM"
  | "PLANT_PART"
  | "PESTICIDE"
  | "FERTILIZER"
  | "LOCATION"
  | "DOSAGE";
export type EmbeddingModel = "word2vec" | "fasttext";
export type LmName = "unigram" | "bigram" | "trigram" | "fourgram" | "lstm";
export type NerModel = "crf" | "transformer";
export type IntentModel = "tfidf_lr" | "muril";
export type RetrievalMethod = "tfidf" | "embedding" | "transformer";
export type SchemeCategory =
  | "income_support"
  | "insurance"
  | "credit"
  | "energy"
  | "soil"
  | "irrigation"
  | "machinery"
  | "organic"
  | "pension";
export type SummaryMethod = "extractive" | "embedding";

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
  text?: string | null;
  models?: LmName[];
}

export interface TokenScore {
  token: string;
  log_prob: number;
  oov: boolean;
  boundary: boolean;
}

export interface LMResult {
  model: LmName;
  metric: "perplexity";
  perplexity: number;
  avg_log_prob: number;
  num_tokens: number;
  token_scores: TokenScore[];
}

export interface ModelEvaluation {
  model: LmName;
  kind: "ngram" | "neural";
  order?: number | null;
  smoothing: string;
  train_perplexity: number;
  val_perplexity: number;
  test_perplexity: number;
  num_ngrams?: number | null;
  num_params?: number | null;
}

export interface LossPoint {
  epoch: number;
  train_loss: number;
  val_loss: number;
  val_perplexity: number;
}

export interface LMCorpusInfo {
  num_sentences: number;
  train_sentences: number;
  val_sentences: number;
  test_sentences: number;
  train_tokens: number;
  vocab_size: number;
  test_oov_rate: number;
  small_corpus: boolean;
  warning?: string | null;
  trained_at?: string | null;
}

export interface PerplexityResponse {
  text?: string | null;
  results: LMResult[];
  evaluation: ModelEvaluation[];
  loss_curve: LossPoint[];
  best_epoch?: number | null;
  corpus?: LMCorpusInfo | null;
  notes: string[];
  mock: boolean;
}

export interface GenerateRequest {
  text: string;
  model?: LmName;
  top_k?: number;
  num_words?: number;
}

export interface Candidate {
  token: string;
  prob: number;
  log_prob: number;
}

export interface GenerateResponse {
  seed: string;
  model: LmName;
  context: string[];
  candidates: Candidate[];
  continuation: { token: string; prob: number }[];
  generated_text: string;
  mock: boolean;
}

export interface ScoreRequest {
  text: string;
  model?: LmName;
}

export interface ScoreResponse {
  text: string;
  model: LmName;
  tokens: TokenScore[];
  perplexity: number;
  total_log_prob: number;
  avg_log_prob: number;
  num_tokens: number;
  num_oov: number;
  mock: boolean;
}

export interface NerRequest {
  text: string;
  model?: NerModel;
}

export interface NerResponse {
  text: string;
  model: NerModel;
  model_name?: string | null;
  tokens: string[];
  tags: string[];
  entities: Entity[];
  mock: boolean;
}

export interface NerModelOutput {
  model: NerModel;
  model_name?: string | null;
  available: boolean;
  tags: string[];
  entities: Entity[];
  error?: string | null;
}

export interface NerCompareResponse {
  text: string;
  tokens: string[];
  outputs: NerModelOutput[];
  agreement?: number | null;
  mock: boolean;
}

export interface EntityMetric {
  label: EntityLabel;
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface NerModelMetrics {
  model: NerModel;
  model_name: string;
  micro: { precision: number; recall: number; f1: number };
  macro_f1: number;
  token_accuracy: number;
  per_label: EntityMetric[];
  confusion: ConfusionMatrix;
}

export interface NerMetricsResponse {
  trained_at?: string | null;
  silver: boolean;
  dataset: {
    num_sentences: number;
    train_sentences: number;
    test_sentences: number;
    num_entities: number;
    label_counts: Record<string, number>;
    test_label_counts: Record<string, number>;
  };
  models: NerModelMetrics[];
  transformer_error?: string | null;
  warning?: string | null;
  mock: boolean;
}

export interface AnnotationSpan {
  start: number;
  end: number;
  label: EntityLabel;
}

export interface SentenceAnnotation {
  id: string;
  text: string;
  doc_id?: string | null;
  spans: AnnotationSpan[];
  updated_at?: string | null;
}

export interface CorpusSentence {
  id: string;
  doc_id: string;
  source?: string | null;
  category?: string | null;
  text: string;
  tokens: { text: string; start: number; end: number }[];
  suggestions: AnnotationSpan[];
  annotation?: SentenceAnnotation | null;
}

export interface SentencesRequest {
  offset?: number;
  limit?: number;
  only_unannotated?: boolean;
}

export interface SentencesResponse {
  total: number;
  annotated: number;
  target_min: number;
  target_max: number;
  offset: number;
  sentences: CorpusSentence[];
  mock: boolean;
}

export interface AnnotationsResponse {
  total: number;
  annotations: SentenceAnnotation[];
  label_counts: Record<string, number>;
  mock: boolean;
}

export interface SaveAnnotationsRequest {
  annotations: SentenceAnnotation[];
  replace?: boolean;
}

export interface SaveAnnotationsResponse {
  saved: number;
  total: number;
  label_counts: Record<string, number>;
  files: Record<string, string>;
  mock: boolean;
}

export interface IntentRequest {
  text: string;
  model?: IntentModel;
}

export interface IntentResponse {
  text: string;
  model: IntentModel;
  model_name?: string | null;
  intent: Intent;
  confidence: number;
  scores: Record<string, number>;
  matched_keywords: string[];
  mock: boolean;
}

export type IntentStyle = "dev" | "hin" | "mix";

export interface IntentClassMetric {
  label: Intent;
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface MisclassifiedExample {
  text: string;
  expected: Intent;
  predicted: Intent;
  confidence: number;
  style: IntentStyle;
}

export interface CrossValidation {
  folds: number;
  accuracy_mean: number;
  accuracy_std: number;
  macro_f1_mean: number;
}

export interface IntentModelMetrics {
  model: IntentModel;
  model_name: string;
  accuracy: number;
  macro_f1: number;
  per_class: IntentClassMetric[];
  confusion: ConfusionMatrix;
  misclassified: MisclassifiedExample[];
  accuracy_by_style: Record<string, number>;
  cross_validation?: CrossValidation | null;
}

export interface IntentDatasetInfo {
  num_examples: number;
  train_examples: number;
  test_examples: number;
  label_counts: Record<string, number>;
  style_counts: Record<string, number>;
  test_label_counts: Record<string, number>;
}

export interface IntentMetricsResponse {
  trained_at?: string | null;
  dataset: IntentDatasetInfo;
  models: IntentModelMetrics[];
  transformer_error?: string | null;
  warning?: string | null;
  mock: boolean;
}

export interface RetrievalRequest {
  query: string;
  method?: RetrievalMethod;
  top_k?: number;
  category?: Intent | null;
}

export interface HighlightSpan {
  field: "question" | "answer";
  start: number;
  end: number;
}

export interface RetrievalHit extends Hit {
  question: string;
  answer: string;
  crop?: string | null;
  origin?: "advisory" | "kcc" | "seed" | null;
  matched_terms: string[];
  highlights: HighlightSpan[];
}

export interface RetrievalResponse {
  query: string;
  normalized_query: string;
  method: RetrievalMethod;
  results: RetrievalHit[];
  latency_ms: number;
  score_kind: string;
  mock: boolean;
}

export interface RetrievalAggregate {
  n: number;
  recall_at_1: number;
  recall_at_3: number;
  recall_at_5: number;
  mrr: number;
}

export interface RetrievalMethodMetrics extends RetrievalAggregate {
  method: RetrievalMethod;
  label: string;
  description: string;
  latency: { mean_ms: number; p50_ms: number; p95_ms: number };
  by_type: Record<string, RetrievalAggregate>;
}

export interface RetrievalOutcome {
  method: RetrievalMethod;
  rank: number | null;
  top: { id: string; question: string; score: number; is_gold: boolean }[];
}

export interface RetrievalFailure {
  id: string;
  query: string;
  type: string;
  gold: { id: string; question: string; answer: string }[];
  outcomes: RetrievalOutcome[];
}

export interface RetrievalMetricsResponse {
  built_at?: string | null;
  kb: {
    num_entries: number;
    by_origin: Record<string, number>;
    by_category: Record<string, number>;
    eval_questions: number;
    eval_by_type: Record<string, number>;
  };
  models: {
    encoder?: string | null;
    reranker?: string | null;
    embedding_dim?: number | null;
    index?: string | null;
    rerank_depth: number;
  };
  methods: RetrievalMethodMetrics[];
  failures: RetrievalFailure[];
  method_errors: Record<string, string>;
  warning?: string | null;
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

export type FollowUpAction = "ask" | "open_mandi" | "open_schemes" | "open_summarizer";
export type ChatRoute = "retrieval" | "mandi" | "schemes" | "weather" | "greeting" | "clarify" | "fallback";

export interface FollowUp {
  text: string;
  action: FollowUpAction;
  params: Record<string, string>;
}

export interface ChatResponse {
  session_id: string;
  reply_hi: string;
  intent: Intent;
  intent_confidence: number;
  confidence: number;
  fallback: boolean;
  route: ChatRoute;
  entities: Entity[];
  sources: SourceRef[];
  retrieved: RetrievalHit[];
  follow_ups: FollowUp[];
  disclaimer: string;
  trace: TraceStep[];
  mock: boolean;
}

export interface MandiPriceRequest {
  crop: string;
  market?: string | null;
  state?: string | null;
  district?: string | null;
  days?: number;
}

export type MandiDataMode = "live" | "cache" | "sample" | "mock";

export interface MandiOption {
  hi: string;
  en: string;
}

export interface MandiOptionsResponse {
  crops: MandiOption[];
  states: MandiOption[];
  live_enabled: boolean;
  mock: boolean;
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
  district?: string | null;
  unit: string;
  latest: PricePoint;
  series: PricePoint[];
  trend: "up" | "down" | "stable";
  change_pct: number;
  advisory_hi: string;
  source: SourceRef;
  data_mode: MandiDataMode;
  markets: string[];
  note?: string | null;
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
  original_chars: number;
  summary_chars: number;
  original_words: number;
  summary_words: number;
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

export type ReportStatus = "ok" | "partial" | "missing" | "error";
export type SanityStatus = "pass" | "warn" | "fail" | "skip";
export type FindingTone = "positive" | "neutral" | "warning" | "critical";
export type LimitationCategory =
  | "wrong_advice"
  | "data_bias"
  | "small_data"
  | "measurement"
  | "coverage"
  | "privacy";
export type LimitationSeverity = "high" | "medium" | "low";

export interface ReportModule {
  key: "corpus" | "embeddings" | "lm" | "ner" | "intent" | "retrieval";
  label_hi: string;
  label_en: string;
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  note_hi?: string | null;
  note_en?: string | null;
}

export interface CountItem {
  item: string;
  count: number;
}

export interface CorpusReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  num_docs: number;
  num_sentences: number;
  num_tokens: number;
  vocab_size: number;
  hapax_count: number;
  type_token_ratio: number;
  avg_doc_len_tokens: number;
  avg_sentence_len_tokens: number;
  english_or_codemixed_pct: number;
  numeric_token_pct: number;
  category_counts: Record<string, number>;
  source_counts: Record<string, number>;
  script_share: Record<string, number>;
  top_terms: CountItem[];
}

export interface EmbeddingModelInfo {
  model: "fasttext" | "word2vec";
  vocab_size: number;
  dim: number;
}

export interface EmbeddingCheck {
  key: string;
  label_hi: string;
  label_en: string;
  status: SanityStatus;
  detail_hi: string;
  detail_en: string;
}

export interface EmbeddingNeighbour {
  word: string;
  category: string;
  score: number;
}

export interface EmbeddingProbe {
  model: "fasttext" | "word2vec";
  word: string;
  category: string;
  hit_rate: number;
  neighbours: EmbeddingNeighbour[];
}

export interface EmbeddingReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  num_docs: number;
  num_sentences: number;
  num_tokens: number;
  vocab_size: number;
  models: EmbeddingModelInfo[];
  checks: EmbeddingCheck[];
  probes: EmbeddingProbe[];
  probe_hit_rate?: number | null;
}

export interface LMModelRow {
  model: string;
  kind: "ngram" | "neural";
  order?: number | null;
  smoothing: string;
  train_perplexity: number;
  val_perplexity: number;
  test_perplexity: number;
  num_ngrams?: number | null;
  num_params?: number | null;
}

export interface LMReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  num_sentences: number;
  train_sentences: number;
  val_sentences: number;
  test_sentences: number;
  vocab_size: number;
  test_oov_rate: number;
  small_corpus: boolean;
  models: LMModelRow[];
  best_model?: string | null;
  best_test_perplexity?: number | null;
  best_epoch?: number | null;
}

export interface MicroScores {
  precision: number;
  recall: number;
  f1: number;
}

export interface NerModelRow {
  model: string;
  model_name: string;
  micro: MicroScores;
  macro_f1: number;
  token_accuracy: number;
}

export interface NerReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  silver: boolean;
  num_sentences: number;
  train_sentences: number;
  test_sentences: number;
  num_entities: number;
  test_entity_count: number;
  label_counts: Record<string, number>;
  models: NerModelRow[];
  best_model?: string | null;
  best_f1?: number | null;
}

export interface IntentClassRow {
  label: string;
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface IntentModelRow {
  model: string;
  model_name: string;
  accuracy: number;
  macro_f1: number;
  per_class: IntentClassRow[];
  confusion?: ConfusionMatrix | null;
  accuracy_by_style: Record<string, number>;
  cv_accuracy?: number | null;
  cv_std?: number | null;
}

export interface IntentReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  num_examples: number;
  train_examples: number;
  test_examples: number;
  label_counts: Record<string, number>;
  style_counts: Record<string, number>;
  models: IntentModelRow[];
  best_model?: string | null;
  best_accuracy?: number | null;
}

export interface RetrievalTypeRow {
  type: string;
  n: number;
  recall_at_1: number;
  recall_at_3: number;
  recall_at_5: number;
  mrr: number;
}

export interface RetrievalMethodRow {
  method: "tfidf" | "embedding" | "transformer";
  label: string;
  recall_at_1: number;
  recall_at_3: number;
  recall_at_5: number;
  mrr: number;
  mean_ms: number;
  p50_ms: number;
  p95_ms: number;
  by_type: Record<string, RetrievalTypeRow>;
}

export interface RetrievalReport {
  status: ReportStatus;
  source?: string | null;
  generated_at?: string | null;
  warning?: string | null;
  num_entries: number;
  by_origin: Record<string, number>;
  by_category: Record<string, number>;
  eval_questions: number;
  eval_by_type: Record<string, number>;
  encoder?: string | null;
  reranker?: string | null;
  index?: string | null;
  methods: RetrievalMethodRow[];
  method_errors: Record<string, string>;
  best_method?: string | null;
  best_mrr?: number | null;
}

export interface Finding {
  id: string;
  tone: FindingTone;
  title_hi: string;
  title_en: string;
  body_hi: string;
  body_en: string;
}

export interface Limitation {
  key: string;
  category: LimitationCategory;
  severity: LimitationSeverity;
  title_hi: string;
  title_en: string;
  body_hi: string;
  body_en: string;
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
  schema_version: number;
  modules: ReportModule[];
  available_modules: number;
  missing_modules: string[];
  module_errors: Record<string, string>;
  corpus?: CorpusReport | null;
  embeddings?: EmbeddingReport | null;
  lm?: LMReport | null;
  ner?: NerReport | null;
  intent?: IntentReport | null;
  retrieval?: RetrievalReport | null;
  findings: Finding[];
  limitations: Limitation[];
}
