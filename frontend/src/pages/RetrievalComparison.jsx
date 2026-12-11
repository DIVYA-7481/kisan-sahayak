import { useState } from "react";
import { RefreshCw, Search, Timer } from "lucide-react";
import { retrievalSearch } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { formatDecimal } from "../lib/format.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import EmptyState from "../components/EmptyState.jsx";
import SourceBadge from "../components/SourceBadge.jsx";
import { ExampleChips, Field, Select, TextInput } from "../components/controls.jsx";
import Highlighted from "./retrieval/Highlighted.jsx";
import RetrievalMetrics from "./retrieval/RetrievalMetrics.jsx";
import { CATEGORY_TONES, METHOD_ORDER, METHOD_SHORT } from "./retrieval/methods.js";

const PAGE = getPage("retrieval");

const COPY = {
  hi: {
    title: "रिट्रीवल तुलना",
    subtitle: "एक ही किसान प्रश्न पर TF-IDF, एम्बेडिंग खोज और reranker के परिणाम अगल-बगल देखें: स्कोर, मेल खाते शब्द और लेटेंसी।",
    query: "क्वेरी",
    queryDesc: "क्वेरी तीनों विधियों पर एक साथ चलती है। मेल खाते शब्द पीले रंग में दिखते हैं।",
    placeholder: "जैसे: गेहूं में पीला रतुआ रोग का इलाज",
    topK: "प्रति विधि परिणाम",
    category: "श्रेणी",
    all: "सभी",
    run: "खोजें",
    examples: "उदाहरण",
    normalized: "सामान्यीकृत क्वेरी",
    scoreNote: "स्कोर अलग-अलग पैमाने के हैं, इसलिए विधियों के बीच सीधे तुलना न करें; रैंक देखें।",
    highlightNote: "पीला रंग शब्दशः मेल दिखाता है। एम्बेडिंग विधियाँ अर्थ से खोजती हैं, इसलिए सही उत्तर में कोई हाइलाइट न हो तो भी वह मान्य हो सकता है।",
    noResults: "कोई परिणाम नहीं",
    noResultsDesc: "इस विधि को कोई मेल नहीं मिला। TF-IDF को क्वेरी का कोई शब्द या अक्षर-खंड साझा करने वाली प्रविष्टि चाहिए।",
    matched: "मेल खाते शब्द",
    loading: "तीनों विधियों पर खोज हो रही है…",
    error: "रिट्रीवल परिणाम नहीं मिले",
    methodError: "यह विधि उपलब्ध नहीं",
    crop: "फसल",
    categories: { disease: "रोग", price: "मंडी भाव", scheme: "योजना", weather: "मौसम", general: "सामान्य" },
    origins: { advisory: "सलाह-पत्र", kcc: "KCC", seed: "नमूना Q&A" },
  },
  en: {
    title: "Retrieval comparison",
    subtitle: "One farmer query through TF-IDF, embedding search and a reranker, side by side: scores, matching words and latency.",
    query: "Query",
    queryDesc: "The query runs through all three methods at once. Matching words are highlighted in yellow.",
    placeholder: "e.g. treatment for yellow rust in wheat",
    topK: "Results per method",
    category: "Category",
    all: "All",
    run: "Search",
    examples: "Examples",
    normalized: "Normalised query",
    scoreNote: "Scores are on different scales, so do not compare them across methods; compare ranks.",
    highlightNote: "Yellow marks literal word matches. The embedding methods match by meaning, so a correct answer with no highlight is still possible.",
    noResults: "No results",
    noResultsDesc: "This method found no match. TF-IDF needs an entry that shares a word or character n-gram with the query.",
    matched: "Matched words",
    loading: "Searching with all three methods…",
    error: "Could not load retrieval results",
    methodError: "This method is unavailable",
    crop: "Crop",
    categories: { disease: "Disease", price: "Mandi price", scheme: "Scheme", weather: "Weather", general: "General" },
    origins: { advisory: "Advisory", kcc: "KCC", seed: "Seed Q&A" },
  },
};

const EXAMPLES = [
  "गेहूं में पीला रतुआ रोग का इलाज",
  "बुढ़ापे में किसानों को हर महीने रकम कैसे मिलेगी",
  "gehu me peela ratua ka ilaaj",
  "एमएसपी क्या है",
];

const INITIAL = { query: EXAMPLES[0], top_k: 5, category: null };

// allSettled so that one method failing (for example an index that was never built) does not hide the others.
const searchAll = async (body) => {
  const settled = await Promise.allSettled(METHOD_ORDER.map((method) => retrievalSearch({ ...body, method })));
  return Object.fromEntries(METHOD_ORDER.map((method, index) => [method, settled[index]]));
};

function HitCard({ hit, c, lang }) {
  const spans = (field) => hit.highlights.filter((span) => span.field === field);
  return (
    <article className="rounded-xl border border-line bg-surface p-3.5 transition hover:border-brand-300 hover:shadow-soft">
      <div className="flex items-start gap-3">
        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-brand-100 font-mono text-xs font-bold text-brand-800 dark:bg-brand-950/60 dark:text-brand-200">
          {hit.rank}
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold leading-snug text-ink">
            <Highlighted text={hit.question} spans={spans("question")} />
          </h3>
          <p className="mt-1 text-sm leading-relaxed text-muted">
            <Highlighted text={hit.answer} spans={spans("answer")} />
          </p>
        </div>
        <span className="shrink-0 rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-ink">
          {formatDecimal(hit.score, 3, lang)}
        </span>
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <Badge tone={CATEGORY_TONES[hit.category] ?? "neutral"}>{c.categories[hit.category] ?? hit.category}</Badge>
        {hit.crop && (
          <Badge tone="earth">
            {c.crop}: {hit.crop}
          </Badge>
        )}
        {hit.origin && <Badge tone="neutral">{c.origins[hit.origin] ?? hit.origin}</Badge>}
      </div>
      {hit.matched_terms.length > 0 && (
        <p className="mt-2 text-[11px] text-muted">
          <span className="font-semibold">{c.matched}:</span> {hit.matched_terms.join(", ")}
        </p>
      )}
      <div className="mt-2.5 border-t border-line pt-2.5">
        <SourceBadge source={hit.source} compact />
      </div>
    </article>
  );
}

function MethodColumn({ method, result, c, lang }) {
  const response = result?.status === "fulfilled" ? result.value : null;
  return (
    <Card
      title={METHOD_SHORT[method]}
      description={response?.score_kind}
      actions={
        response && (
          <Badge tone="sky">
            <Timer size={12} /> {formatDecimal(response.latency_ms, 1, lang)} ms
          </Badge>
        )
      }
    >
      {result?.status === "rejected" ? (
        <ErrorBanner error={result.reason} title={c.methodError} />
      ) : response?.results.length ? (
        <div className="space-y-3">
          {response.results.map((hit) => (
            <HitCard key={hit.doc_id} hit={hit} c={c} lang={lang} />
          ))}
        </div>
      ) : (
        <EmptyState compact icon={Search} title={c.noResults} description={c.noResultsDesc} />
      )}
    </Card>
  );
}

export default function RetrievalComparison() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const [query, setQuery] = useState(INITIAL.query);
  const [topK, setTopK] = useState(INITIAL.top_k);
  const [category, setCategory] = useState("");
  const { data, loading, execute } = useRequest(searchAll, { immediate: true, initialArgs: [INITIAL] });

  const run = (body = { query, top_k: topK, category: category || null }) => {
    if (!body.query.trim()) return;
    execute(body).catch(() => {});
  };

  const pickExample = (example) => {
    setQuery(example);
    run({ query: example, top_k: topK, category: category || null });
  };

  const submit = (event) => {
    event.preventDefault();
    run();
  };

  const normalized = data && Object.values(data).find((item) => item.status === "fulfilled")?.value.normalized_query;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={Object.values(data ?? {}).some((r) => r.status === "fulfilled" && r.value?.mock)}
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
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[auto_auto_1fr] xl:items-end">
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
            <Button type="submit" icon={Search} disabled={loading || !query.trim()} className="xl:justify-self-start">
              {loading ? t("common.loading") : c.run}
            </Button>
          </div>
          <ExampleChips label={c.examples} items={EXAMPLES} onPick={pickExample} />
        </form>
      </Card>

      {loading && !data ? (
        <PageLoader label={c.loading} />
      ) : (
        data && (
          <div className="space-y-4">
            <div className="rounded-xl border border-line bg-surface-2/40 px-3 py-2 text-xs text-muted">
              {normalized && (
                <p>
                  <span className="font-semibold text-ink">{c.normalized}:</span>{" "}
                  <span className="font-mono">{normalized}</span>
                </p>
              )}
              <p>{c.scoreNote}</p>
              <p>{c.highlightNote}</p>
            </div>
            <div className={`grid gap-5 xl:grid-cols-3 ${loading ? "opacity-60" : ""}`}>
              {METHOD_ORDER.map((method) => (
                <MethodColumn key={method} method={method} result={data[method]} c={c} lang={lang} />
              ))}
            </div>
          </div>
        )
      )}

      <RetrievalMetrics lang={lang} theme={theme} />
    </>
  );
}
