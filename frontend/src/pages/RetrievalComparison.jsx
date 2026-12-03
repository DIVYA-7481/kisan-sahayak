import { useState } from "react";
import { ArrowUpRight, GitCompareArrows, RefreshCw, Search, Timer, Trophy } from "lucide-react";
import { retrievalSearch } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { formatDecimal, formatNumber } from "../lib/format.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import StatTile from "../components/StatTile.jsx";
import DataTable from "../components/DataTable.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader, { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import EmptyState from "../components/EmptyState.jsx";
import SourceBadge from "../components/SourceBadge.jsx";
import { ExampleChips, Field, SegmentedControl, Select, TextInput } from "../components/controls.jsx";

const PAGE = getPage("retrieval");

const COPY = {
  hi: {
    title: "रिट्रीवल तुलना",
    subtitle: "एक ही किसान प्रश्न पर TF-IDF, एम्बेडिंग और transformer reranker के परिणाम, स्कोर और लेटेंसी की तुलना करें।",
    query: "क्वेरी",
    queryDesc: "क्वेरी सामान्यीकृत होकर तीनों विधियों पर चलती है; नीचे सर्वोत्तम दस्तावेज़ और स्रोत देखें।",
    placeholder: "जैसे: गेहूं में पीला रतुआ रोग का इलाज",
    method: "विधि",
    topK: "शीर्ष परिणाम",
    category: "श्रेणी",
    all: "सभी",
    run: "खोजें",
    examples: "उदाहरण",
    results: "परिणाम",
    resultsDesc: "रैंक, स्कोर, स्निपेट और स्रोत के साथ शीर्ष दस्तावेज़।",
    latency: "लेटेंसी",
    resultCount: "परिणाम",
    topScore: "शीर्ष स्कोर",
    normalized: "सामान्यीकृत क्वेरी",
    rank: "रैंक",
    score: "स्कोर",
    source: "स्रोत",
    noResults: "कोई दस्तावेज़ नहीं मिला",
    noResultsDesc: "इस क्वेरी और श्रेणी के लिए नमूना कॉर्पस में कोई मेल नहीं है। क्वेरी बदलें या श्रेणी हटाएँ।",
    compare: "तीनों विधियों की तुलना",
    compareDesc: "एक ही क्वेरी पर तीनों रिट्रीवल विधियों का शीर्ष परिणाम, स्कोर और समय।",
    compareRun: "तुलना चलाएँ",
    comparison: "विधि तुलना",
    best: "सर्वोत्तम",
    methodCol: "विधि",
    topResult: "शीर्ष परिणाम",
    hits: "हिट",
    compareEmpty: "तुलना के लिए बटन दबाएँ।",
    note: "लेटेंसी नमूना है; वास्तविक सूचकांक बनने पर वही प्रतिक्रिया contract भरेगा।",
    loading: "दस्तावेज़ खोजे जा रहे हैं…",
    error: "रिट्रीवल परिणाम नहीं मिले",
    compareError: "तुलना नहीं हो सकी",
    methods: {
      tfidf: "TF-IDF",
      embedding: "एम्बेडिंग",
      transformer: "Transformer",
    },
    methodNotes: {
      tfidf: "शब्द-आधारित; तेज़ और पारदर्शी।",
      embedding: "अर्थ-आधारित; समानार्थी शब्दों को पकड़ता है।",
      transformer: "Reranker; इरादा और शीर्षक को बोनस देता है।",
    },
    categories: {
      disease: "रोग",
      price: "मंडी भाव",
      scheme: "योजना",
      weather: "मौसम",
      general: "सामान्य",
    },
  },
  en: {
    title: "Retrieval comparison",
    subtitle: "Compare TF-IDF, embeddings and a transformer reranker on the same farmer query — results, scores and latency side by side.",
    query: "Query",
    queryDesc: "The query is normalised and sent to all three methods; inspect the best documents and their sources below.",
    placeholder: "e.g. treatment for yellow rust in wheat",
    method: "Method",
    topK: "Top results",
    category: "Category",
    all: "All",
    run: "Search",
    examples: "Examples",
    results: "Results",
    resultsDesc: "Top documents with rank, score, snippet and source.",
    latency: "Latency",
    resultCount: "Results",
    topScore: "Top score",
    normalized: "Normalised query",
    rank: "Rank",
    score: "Score",
    source: "Source",
    noResults: "No documents found",
    noResultsDesc: "Nothing in the sample corpus matches this query and category. Change the query or clear the category.",
    compare: "Compare all methods",
    compareDesc: "Top result, score and timing for all three retrieval methods on the same query.",
    compareRun: "Run comparison",
    comparison: "Method comparison",
    best: "Best",
    methodCol: "Method",
    topResult: "Top result",
    hits: "Hits",
    compareEmpty: "Press the button to compare methods.",
    note: "Latency is simulated; the same response contract will carry the real index later.",
    loading: "Searching documents…",
    error: "Could not load retrieval results",
    compareError: "Comparison failed",
    methods: {
      tfidf: "TF-IDF",
      embedding: "Embedding",
      transformer: "Transformer",
    },
    methodNotes: {
      tfidf: "Lexical; fast and transparent.",
      embedding: "Semantic; catches synonyms and related terms.",
      transformer: "Reranker; adds intent and title bonuses.",
    },
    categories: {
      disease: "Disease",
      price: "Mandi price",
      scheme: "Scheme",
      weather: "Weather",
      general: "General",
    },
  },
};

const METHODS = [
  { value: "tfidf", label: "TF-IDF" },
  { value: "embedding", label: "Embedding" },
  { value: "transformer", label: "Transformer" },
];

const CATEGORY_TONES = {
  disease: "red",
  price: "harvest",
  scheme: "brand",
  weather: "sky",
  general: "neutral",
};

const EXAMPLES = [
  "गेहूं में पीला रतुआ रोग का इलाज",
  "गेहूं का मंडी भाव कैसे देखें",
  "फसल बीमा योजना के लिए क्या जरूरी है",
  "शीतलहर से फसल कैसे बचाएँ",
];

const INITIAL_QUERY = EXAMPLES[0];
const INITIAL = { query: INITIAL_QUERY, method: "tfidf", top_k: 5, category: null };

export default function RetrievalComparison() {
  const { lang, t } = usePreferences();
  const c = COPY[lang];
  const [query, setQuery] = useState(INITIAL.query);
  const [method, setMethod] = useState(INITIAL.method);
  const [topK, setTopK] = useState(INITIAL.top_k);
  const [category, setCategory] = useState("");
  const [comparison, setComparison] = useState(null);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState(null);
  const { data, loading, error, execute } = useRequest(retrievalSearch, {
    immediate: true,
    initialArgs: [INITIAL],
  });

  const run = (body = { query, method, top_k: topK, category: category || null }) => {
    if (!body.query.trim()) return;
    setComparison(null);
    setCompareError(null);
    execute(body).catch(() => {});
  };

  const pickExample = (example) => {
    setQuery(example);
    run({ query: example, method, top_k: topK, category: category || null });
  };

  const submit = (event) => {
    event.preventDefault();
    run();
  };

  const compare = async () => {
    if (!query.trim()) return;
    setCompareLoading(true);
    setCompareError(null);
    try {
      const results = await Promise.all(
        METHODS.map((item) =>
          retrievalSearch({
            query,
            method: item.value,
            top_k: topK,
            category: category || null,
          }),
        ),
      );
      setComparison(results);
    } catch (cause) {
      setCompareError(cause);
    } finally {
      setCompareLoading(false);
    }
  };

  const bestComparison = comparison
    ? comparison.reduce(
        (best, item) =>
          item.results[0] && (!best || item.results[0].score > best.results[0].score) ? item : best,
        null,
      )
    : null;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => run()} disabled={loading}>
            {t("common.refresh")}
          </Button>
        }
      />

      <Card title={c.query} description={c.queryDesc} className="mb-5">
        <form onSubmit={submit} className="space-y-4">
          <Field label={c.query} htmlFor="retrieval-query">
            <TextInput
              id="retrieval-query"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={c.placeholder}
              autoComplete="off"
            />
          </Field>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[auto_auto_auto_auto_1fr] xl:items-end">
            <Field label={c.method}>
              <SegmentedControl ariaLabel={c.method} value={method} onChange={setMethod} options={METHODS} />
            </Field>
            <Field label={c.topK} htmlFor="retrieval-topk">
              <Select
                id="retrieval-topk"
                value={String(topK)}
                onChange={(event) => setTopK(Number(event.target.value))}
                options={[3, 5, 8].map((value) => ({ value: String(value), label: String(value) }))}
              />
            </Field>
            <Field label={c.category} htmlFor="retrieval-category">
              <Select
                id="retrieval-category"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                options={[
                  { value: "", label: c.all },
                  ...Object.entries(c.categories).map(([value, label]) => ({ value, label })),
                ]}
              />
            </Field>
            <Button type="submit" icon={Search} disabled={loading || !query.trim()}>
              {loading ? t("common.loading") : c.run}
            </Button>
          </div>
          <ExampleChips label={c.examples} items={EXAMPLES} onPick={pickExample} />
        </form>
      </Card>

      {error && <ErrorBanner error={error} title={c.error} onRetry={() => run()} className="mb-5" />}

      {loading && !data ? (
        <PageLoader label={c.loading} />
      ) : data ? (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              label={c.resultCount}
              value={formatNumber(data.results.length, lang)}
              hint={`${c.topK} = ${data.results.length}`}
              icon={Search}
            />
            <StatTile
              label={c.latency}
              value={`${formatDecimal(data.latency_ms, 1, lang)} ms`}
              hint={c.methods[data.method]}
              icon={Timer}
              tone="earth"
            />
            <StatTile
              label={c.topScore}
              value={data.results[0] ? formatDecimal(data.results[0].score, 3, lang) : "—"}
              hint={data.results[0]?.doc_id}
              icon={Trophy}
              tone="harvest"
            />
            <StatTile
              label={c.methodCol}
              value={c.methods[data.method]}
              hint={c.methodNotes[data.method]}
              icon={GitCompareArrows}
              tone="sky"
            />
          </div>

          <Card title={c.results} description={c.resultsDesc}>
            <div className="mb-4 rounded-xl border border-line bg-surface-2/40 px-3 py-2 text-xs text-muted">
              <span className="font-semibold text-ink">{c.normalized}:</span>{" "}
              <span className="font-mono">{data.normalized_query}</span>
            </div>

            {data.results.length ? (
              <div className="space-y-3">
                {data.results.map((hit) => (
                  <article
                    key={hit.doc_id}
                    className="rounded-xl border border-line bg-surface p-4 transition hover:border-brand-300 hover:shadow-soft"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-brand-100 font-mono text-xs font-bold text-brand-800 dark:bg-brand-950/60 dark:text-brand-200">
                          {hit.rank}
                        </span>
                        <div className="min-w-0">
                          <h3 className="font-semibold leading-snug text-ink">{hit.title}</h3>
                          <p className="mt-1 text-sm leading-relaxed text-muted">{hit.snippet}</p>
                        </div>
                      </div>
                      <div className="flex shrink-0 flex-wrap items-center gap-2">
                        <Badge tone={CATEGORY_TONES[hit.category] ?? "neutral"}>
                          {c.categories[hit.category] ?? hit.category}
                        </Badge>
                        <Badge tone="neutral">
                          {c.score} · {formatDecimal(hit.score, 3, lang)}
                        </Badge>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
                      <span className="font-mono text-[10px] uppercase tracking-wide text-muted">{hit.doc_id}</span>
                      <SourceBadge source={hit.source} compact />
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <EmptyState title={c.noResults} description={c.noResultsDesc} icon={Search} />
            )}
          </Card>

          <Card
            title={c.compare}
            description={c.compareDesc}
            actions={
              <Button variant="secondary" size="sm" icon={GitCompareArrows} onClick={compare} disabled={compareLoading || !query.trim()}>
                {compareLoading ? t("common.loading") : c.compareRun}
              </Button>
            }
          >
            {compareError && <ErrorBanner error={compareError} title={c.compareError} onRetry={compare} className="mb-3" />}
            {compareLoading ? (
              <Loader label={t("common.loading")} compact />
            ) : comparison ? (
              <DataTable
                caption={c.comparison}
                rows={comparison.map((result) => ({
                  id: result.method,
                  method: result.method,
                  title: result.results[0]?.title,
                  score: result.results[0]?.score,
                  latency: result.latency_ms,
                  count: result.results.length,
                  best: result.method === bestComparison?.method,
                }))}
                columns={[
                  {
                    key: "method",
                    header: c.methodCol,
                    render: (row) => (
                      <div className="flex items-center gap-2">
                        <span className="font-medium">{c.methods[row.method]}</span>
                        {row.best && <Badge tone="harvest">{c.best}</Badge>}
                      </div>
                    ),
                  },
                  {
                    key: "title",
                    header: c.topResult,
                    render: (row) => row.title ?? <span className="text-muted">—</span>,
                  },
                  {
                    key: "score",
                    header: c.score,
                    align: "right",
                    render: (row) => (row.score === undefined ? "—" : formatDecimal(row.score, 3, lang)),
                  },
                  {
                    key: "latency",
                    header: c.latency,
                    align: "right",
                    render: (row) => `${formatDecimal(row.latency, 1, lang)} ms`,
                  },
                  { key: "count", header: c.hits, align: "right" },
                ]}
                dense
              />
            ) : (
              <EmptyState title={c.compareEmpty} icon={ArrowUpRight} compact />
            )}
            <p className="mt-3 text-xs text-muted">{c.note}</p>
          </Card>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}
    </>
  );
}
