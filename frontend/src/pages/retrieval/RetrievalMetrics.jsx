import { AlertTriangle, BookOpen, ClipboardCheck, Database, Timer, Trophy } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { retrievalMetrics } from "../../api/client";
import { useRequest } from "../../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../../lib/chartTheme.js";
import { formatDecimal, formatNumber } from "../../lib/format.js";
import Badge from "../../components/Badge.jsx";
import Card from "../../components/Card.jsx";
import ChartCard from "../../components/ChartCard.jsx";
import ChartTooltip from "../../components/ChartTooltip.jsx";
import DataTable from "../../components/DataTable.jsx";
import EmptyState from "../../components/EmptyState.jsx";
import ErrorBanner from "../../components/ErrorBanner.jsx";
import Loader from "../../components/Loader.jsx";
import StatTile from "../../components/StatTile.jsx";
import { METHOD_ORDER, METHOD_SHORT } from "./methods.js";

const COPY = {
  hi: {
    loading: "मेट्रिक्स लोड हो रहे हैं…",
    error: "मेट्रिक्स उपलब्ध नहीं",
    sectionTitle: "रिट्रीवल मूल्यांकन",
    kbEntries: "ज्ञान-आधार प्रविष्टियाँ",
    evalQuestions: "मूल्यांकन प्रश्न",
    bestMrr: "सर्वोत्तम MRR",
    fastest: "सबसे तेज़ (p50)",
    tableTitle: "विधियों की तुलना",
    tableDesc: "एक ही मूल्यांकन सेट पर। Recall@k = शीर्ष k में कोई भी स्वीकार्य उत्तर; MRR = पहले सही उत्तर की रैंक का व्युत्क्रम, औसत।",
    method: "विधि",
    latency: "लेटेंसी p50 / p95",
    chartTitle: "मेट्रिक्स का तुलना चार्ट",
    chartDesc: "हर मेट्रिक पर तीनों विधियाँ (ऊँचा बेहतर)।",
    typeTitle: "प्रश्न-प्रकार के अनुसार Recall@1",
    typeDesc: "शब्द-मेल वाले प्रश्नों पर लगभग सब ठीक रहते हैं; अंतर पर्यायवाची और हिंग्लिश प्रश्नों में दिखता है।",
    type: "प्रकार",
    types: { lexical: "शब्द-मेल", paraphrase: "अन्य शब्दों में", keyword: "कीवर्ड", hinglish: "हिंग्लिश" },
    failTitle: "विफलता के उदाहरण",
    failDesc: "वे प्रश्न जिन पर कम से कम एक विधि पहली रैंक पर नहीं पहुँची; सबसे बुरे पहले।",
    gold: "स्वीकार्य उत्तर",
    notFound: "नहीं मिला",
    top1: "शीर्ष परिणाम",
    noFailures: "कोई विफलता नहीं",
    noFailuresDesc: "सभी विधियों ने हर प्रश्न का सही उत्तर पहली रैंक पर दिया। यह छोटे सेट की सीमा भी हो सकती है।",
    unavailable: "उपलब्ध नहीं",
    builtAt: "बनाया गया",
    models: "मॉडल",
  },
  en: {
    loading: "Loading metrics…",
    error: "Metrics unavailable",
    sectionTitle: "Retrieval evaluation",
    kbEntries: "Knowledge-base entries",
    evalQuestions: "Evaluation questions",
    bestMrr: "Best MRR",
    fastest: "Fastest (p50)",
    tableTitle: "Method comparison",
    tableDesc: "All methods on the same evaluation set. Recall@k = any acceptable answer in the top k; MRR = mean reciprocal rank of the first correct answer.",
    method: "Method",
    latency: "Latency p50 / p95",
    chartTitle: "Metric comparison chart",
    chartDesc: "All three methods on every metric (higher is better).",
    typeTitle: "Recall@1 by question type",
    typeDesc: "Questions that share words with the answer are easy for everyone; the gap shows up on paraphrases and Hinglish.",
    type: "Type",
    types: { lexical: "Lexical", paraphrase: "Paraphrase", keyword: "Keyword", hinglish: "Hinglish" },
    failTitle: "Failure cases",
    failDesc: "Questions where at least one method missed rank 1, worst first.",
    gold: "Acceptable answer",
    notFound: "not found",
    top1: "Top result",
    noFailures: "No failures",
    noFailuresDesc: "Every method answered every question at rank 1. This can also be a limit of the small set.",
    unavailable: "not available",
    builtAt: "Built",
    models: "Models",
  },
};

function rankTone(rank) {
  if (rank === 1) return "brand";
  if (rank) return "harvest";
  return "red";
}

export default function RetrievalMetrics({ lang, theme }) {
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const { data, loading, error, execute } = useRequest(retrievalMetrics, { immediate: true });

  if (loading && !data) return <Loader label={c.loading} />;
  if (error) return <ErrorBanner error={error} title={c.error} onRetry={() => execute().catch(() => {})} />;
  if (!data) return null;

  const methods = METHOD_ORDER.map((key) => data.methods.find((item) => item.method === key)).filter(Boolean);
  const best = (pick, lower = false) =>
    methods.reduce((top, item) => (top === null || (lower ? pick(item) < pick(top) : pick(item) > pick(top)) ? item : top), null);
  const bestMrr = best((item) => item.mrr);
  const fastest = best((item) => item.latency.p50_ms, true);
  const types = Object.keys(data.kb.eval_by_type);

  const chartData = [
    { name: "Recall@1", key: "recall_at_1" },
    { name: "Recall@3", key: "recall_at_3" },
    { name: "Recall@5", key: "recall_at_5" },
    { name: "MRR", key: "mrr" },
  ].map(({ name, key }) => ({
    name,
    ...Object.fromEntries(methods.map((item) => [item.method, item[key]])),
  }));
  const barColor = { tfidf: colors.palette[3], embedding: colors.palette[0], transformer: colors.palette[4] };
  const errors = Object.entries(data.method_errors ?? {});

  return (
    <section className="mt-8 space-y-5" aria-label={c.sectionTitle}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-xl font-bold text-ink">{c.sectionTitle}</h2>
        {data.mock && <Badge tone="harvest">mock</Badge>}
      </div>

      {(data.warning || errors.length > 0) && (
        <div className="flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/60 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
          <div className="min-w-0 space-y-1 text-xs leading-relaxed">
            {data.warning && <p>{data.warning}</p>}
            {errors.map(([method, message]) => (
              <p key={method}>
                <span className="font-semibold">
                  {METHOD_SHORT[method]} {c.unavailable}:
                </span>{" "}
                {message}
              </p>
            ))}
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label={c.kbEntries}
          value={formatNumber(data.kb.num_entries, lang)}
          hint={Object.entries(data.kb.by_origin).map(([origin, count]) => `${origin} ${count}`).join(" · ")}
          icon={Database}
        />
        <StatTile
          label={c.evalQuestions}
          value={formatNumber(data.kb.eval_questions, lang)}
          hint={types.map((type) => `${c.types[type] ?? type} ${data.kb.eval_by_type[type]}`).join(" · ")}
          icon={ClipboardCheck}
          tone="earth"
        />
        {bestMrr && (
          <StatTile
            label={c.bestMrr}
            value={formatDecimal(bestMrr.mrr, 3, lang)}
            hint={METHOD_SHORT[bestMrr.method]}
            icon={Trophy}
            tone="harvest"
          />
        )}
        {fastest && (
          <StatTile
            label={c.fastest}
            value={`${formatDecimal(fastest.latency.p50_ms, 1, lang)} ms`}
            hint={METHOD_SHORT[fastest.method]}
            icon={Timer}
            tone="sky"
          />
        )}
      </div>

      <Card title={c.tableTitle} description={c.tableDesc}>
        <DataTable
          caption={c.tableTitle}
          dense
          rows={methods.map((item) => ({ ...item, id: item.method }))}
          columns={[
            {
              key: "method",
              header: c.method,
              render: (row) => (
                <span>
                  <span className="font-semibold">{METHOD_SHORT[row.method]}</span>
                  <span className="mt-0.5 block max-w-xs text-[11px] font-normal text-muted">{row.description}</span>
                </span>
              ),
            },
            ...[
              ["recall_at_1", "Recall@1"],
              ["recall_at_3", "Recall@3"],
              ["recall_at_5", "Recall@5"],
              ["mrr", "MRR"],
            ].map(([key, header]) => ({
              key,
              header,
              align: "right",
              render: (row) => (
                <span className={row[key] === Math.max(...methods.map((item) => item[key])) ? "font-bold text-brand-700 dark:text-brand-300" : ""}>
                  {formatDecimal(row[key], 3, lang)}
                </span>
              ),
            })),
            {
              key: "latency",
              header: c.latency,
              align: "right",
              render: (row) => `${formatDecimal(row.latency.p50_ms, 1, lang)} / ${formatDecimal(row.latency.p95_ms, 1, lang)} ms`,
            },
          ]}
        />
        {data.models.encoder && (
          <p className="mt-3 text-xs text-muted">
            {c.models}: {data.models.encoder}
            {data.models.reranker ? ` · ${data.models.reranker}` : ""}
            {data.models.index ? ` · ${data.models.index}` : ""}
          </p>
        )}
      </Card>

      <div className="grid gap-5 xl:grid-cols-2">
        <ChartCard title={c.chartTitle} description={c.chartDesc} height={300}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
              <CartesianGrid vertical={false} stroke={colors.grid} />
              <XAxis
                dataKey="name"
                tick={{ fontSize: 11 }}
                stroke={colors.axis}
                interval={0}
                height={X_TITLE_HEIGHT}
                label={xTitle(pick(lang, "मेट्रिक", "Metric"), colors)}
              />
              <YAxis
                domain={[0, 1]}
                tick={{ fontSize: 11 }}
                stroke={colors.axis}
                label={yTitle(pick(lang, "स्कोर (0-1, अधिक बेहतर)", "Score (0-1, higher is better)"), colors)}
              />
              <Tooltip content={<ChartTooltip valueFormatter={(value) => formatDecimal(value, 3, lang)} />} cursor={{ fill: colors.cursor }} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              {methods.map((item) => (
                <Bar
                  key={item.method}
                  isAnimationActive={false}
                  dataKey={item.method}
                  name={METHOD_SHORT[item.method]}
                  fill={barColor[item.method]}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <Card title={c.typeTitle} description={c.typeDesc}>
          <DataTable
            caption={c.typeTitle}
            dense
            rows={types.map((type) => ({ id: type, type }))}
            columns={[
              {
                key: "type",
                header: c.type,
                render: (row) => (
                  <span>
                    <span className="font-semibold">{c.types[row.type] ?? row.type}</span>
                    <span className="ml-1.5 text-[11px] text-muted">n={data.kb.eval_by_type[row.type]}</span>
                  </span>
                ),
              },
              ...methods.map((item) => ({
                key: item.method,
                header: METHOD_SHORT[item.method],
                align: "right",
                render: (row) => formatDecimal(item.by_type[row.type]?.recall_at_1 ?? 0, 2, lang),
              })),
            ]}
          />
        </Card>
      </div>

      <Card title={`${c.failTitle} (${data.failures.length})`} description={c.failDesc}>
        {data.failures.length ? (
          <ul className="divide-y divide-line">
            {data.failures.map((failure) => (
              <li key={failure.id} className="space-y-2 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-ink">{failure.query}</p>
                  <Badge tone="neutral">{c.types[failure.type] ?? failure.type}</Badge>
                </div>
                <p className="flex items-start gap-1.5 text-xs text-muted">
                  <BookOpen size={13} className="mt-0.5 shrink-0" />
                  <span>
                    <span className="font-semibold text-ink">{c.gold}:</span>{" "}
                    {failure.gold.map((item) => item.question).join(" · ")}
                  </span>
                </p>
                <div className="grid gap-2 md:grid-cols-3">
                  {METHOD_ORDER.map((key) => failure.outcomes.find((outcome) => outcome.method === key))
                    .filter(Boolean)
                    .map((outcome) => (
                      <div key={outcome.method} className="rounded-xl border border-line bg-surface-2/40 p-2.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{METHOD_SHORT[outcome.method]}</span>
                          <Badge tone={rankTone(outcome.rank)}>
                            {outcome.rank ? `#${outcome.rank}` : c.notFound}
                          </Badge>
                        </div>
                        {outcome.top[0] && (
                          <p className="mt-1.5 leading-snug text-muted">
                            <span className="font-semibold">{c.top1}:</span> {outcome.top[0].question}{" "}
                            <span className="font-mono">({formatDecimal(outcome.top[0].score, 3, lang)})</span>
                          </p>
                        )}
                      </div>
                    ))}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState compact title={c.noFailures} description={c.noFailuresDesc} />
        )}
      </Card>

      {data.built_at && (
        <p className="text-right text-xs text-muted">
          {c.builtAt}: {new Date(data.built_at).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN")}
        </p>
      )}
    </section>
  );
}
