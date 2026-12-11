import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Crosshair, Gauge, RefreshCw, Target } from "lucide-react";
import { intentPredict } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../lib/chartTheme.js";
import { formatPercent } from "../lib/format.js";
import { cn } from "../lib/cn.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import ChartCard from "../components/ChartCard.jsx";
import DataTable from "../components/DataTable.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader, { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import { ExampleChips, Field, SegmentedControl, Textarea } from "../components/controls.jsx";
import ChartTooltip from "../components/ChartTooltip.jsx";
import IntentMetrics from "./intent/IntentMetrics.jsx";
import { INTENT_LABELS } from "./intent/labels.js";

const PAGE = getPage("intent");

const COPY = {
  hi: {
    title: "इरादा वर्गीकरण",
    subtitle: "किसान का प्रश्न किस बारे में है — रोग, मंडी भाव, योजना, मौसम या सामान्य बातचीत? पाँच-वर्गीय क्लासिफायर का परिणाम देखें।",
    input: "प्रश्न लिखें",
    inputDesc: "एक प्रश्न एक इरादा लौटाता है; बहु-इरादा प्रश्नों पर अभी एक ही लेबल चुना जाता है।",
    text: "हिन्दी प्रश्न",
    model: "क्लासिफायर",
    run: "इरादा पहचानें",
    examples: "उदाहरण",
    predicted: "अनुमानित इरादा",
    confidence: "विश्वास",
    matched: "निर्णायक शब्द",
    noMatched: "कोई स्पष्ट शब्द नहीं; सामान्य वर्ग का प्रभाव।",
    noKeywordsMuril: "MuRIL पूरे वाक्य का एक प्रतिनिधित्व बनाता है, इसलिए शब्द-स्तर के संकेत नहीं मिलते।",
    distribution: "सभी वर्गों के स्कोर",
    distributionDesc: "सभी पाँच वर्गों की संभावनाएँ (योग 100%); सबसे ऊँची अनुमानित इरादा है।",
    table: "स्कोर तालिका",
    intent: "इरादा",
    score: "स्कोर",
    rank: "रैंक",
    modelLabel: "मॉडल",
    note: "मॉडल की सटीकता, confusion matrix और गलत उदाहरण नीचे ‘मॉडल मूल्यांकन’ में हैं।",
    loading: "इरादा पहचाना जा रहा है…",
    error: "इरादा परिणाम नहीं मिला",
    topAlternative: "दूसरा सबसे संभावित",
    margin: "अंतर",
    multiIntent: "बहु-इरादा प्रश्न अभी समर्थित नहीं",
    labels: INTENT_LABELS.hi,
  },
  en: {
    title: "Intent classifier",
    subtitle: "What is the farmer asking about — a disease, mandi price, scheme, weather or general conversation? Inspect the five-class classifier output.",
    input: "Enter a query",
    inputDesc: "One query returns one intent; multi-intent questions currently receive a single label.",
    text: "Hindi query",
    model: "Classifier",
    run: "Detect intent",
    examples: "Examples",
    predicted: "Predicted intent",
    confidence: "Confidence",
    matched: "Deciding terms",
    noMatched: "No strong terms; the general class dominates.",
    noKeywordsMuril: "MuRIL encodes the whole query as one vector, so it has no word-level evidence to show.",
    distribution: "Scores across classes",
    distributionDesc: "Probabilities over all five classes (they sum to 100%); the highest is the predicted intent.",
    table: "Score table",
    intent: "Intent",
    score: "Score",
    rank: "Rank",
    modelLabel: "Model",
    note: "Accuracy, the confusion matrix and misclassified examples are under “Model evaluation” below.",
    loading: "Detecting intent…",
    error: "Could not detect intent",
    topAlternative: "Runner-up",
    margin: "Margin",
    multiIntent: "Multi-intent queries are not supported yet",
    labels: INTENT_LABELS.en,
  },
};

const MODELS = [
  { value: "tfidf_lr", label: "TF-IDF + LR" },
  { value: "muril", label: "MuRIL" },
];

const EXAMPLES = [
  "गेहूं में पीला रतुआ रोग लगा है, क्या करें?",
  "आज मंडी में गेहूं का भाव क्या है?",
  "पीएम-किसान योजना के लिए कैसे आवेदन करें?",
  "अगले तीन दिन में बारिश होगी या नहीं?",
  "नमस्ते, आप कैसे मदद कर सकते हैं?",
  "kal baarish hogi ya nahi",
  "tomato का आज का rate क्या है",
  "PM Kisan की next installment कब आएगी",
];

const INITIAL_TEXT = EXAMPLES[0];

export default function IntentClassifier() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [text, setText] = useState(INITIAL_TEXT);
  const [model, setModel] = useState("tfidf_lr");
  const { data, loading, error, execute } = useRequest(intentPredict, {
    immediate: true,
    initialArgs: [{ text: INITIAL_TEXT, model: "tfidf_lr" }],
  });

  const run = (body = { text, model }) => {
    if (!body.text.trim()) return;
    execute(body).catch(() => {});
  };

  const pickExample = (example) => {
    setText(example);
    run({ text: example, model });
  };

  const submit = (event) => {
    event.preventDefault();
    run();
  };

  const scores = data
    ? Object.entries(data.scores)
        .map(([intent, score]) => ({
          intent,
          label: c.labels[intent] ?? intent,
          score,
        }))
        .sort((a, b) => b.score - a.score)
    : [];
  const runnerUp = scores[1];

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={data ? data.mock : true}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => run()} disabled={loading}>
            {t("common.refresh")}
          </Button>
        }
      />

      <Card title={c.input} description={c.inputDesc} className="mb-5">
        <form onSubmit={submit} className="space-y-4">
          <Field label={c.text} htmlFor="intent-text">
            <Textarea
              id="intent-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              className="min-h-24"
              placeholder={INITIAL_TEXT}
            />
          </Field>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <Field label={c.model}>
              <SegmentedControl ariaLabel={c.model} value={model} onChange={setModel} options={MODELS} />
            </Field>
            <Button type="submit" icon={Target} disabled={loading || !text.trim()}>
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
          <div className="surface-card relative overflow-hidden p-5 md:p-6">
            <div className="pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-brand-500/10 blur-2xl" />
            <div className="relative flex flex-wrap items-start justify-between gap-4">
              <div className="min-w-0">
                <p className="muted-label">{c.predicted}</p>
                <p className="mt-1 font-display text-3xl font-bold tracking-tight text-ink md:text-4xl">
                  {c.labels[data.intent] ?? data.intent}
                </p>
                <p className="mt-1 font-mono text-xs uppercase tracking-wide text-muted">{data.intent}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="brand" dot>
                  {formatPercent(data.confidence, 1, lang)} {c.confidence}
                </Badge>
                <Badge tone="neutral">{data.model_name ?? (data.model === "muril" ? "MuRIL" : "TF-IDF + LR")}</Badge>
              </div>
            </div>

            <div className="relative mt-4 h-2.5 overflow-hidden rounded-full bg-surface-2">
              <div
                className="h-full rounded-full bg-gradient-to-r from-brand-500 to-harvest-400"
                style={{ width: `${Math.max(2, data.confidence * 100)}%` }}
              />
            </div>

            <div className="relative mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                <p className="muted-label">{c.matched}</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {data.matched_keywords.length ? (
                    data.matched_keywords.map((keyword) => (
                      <span key={keyword} className="chip">
                        {keyword}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-muted">{data.model === "muril" && !data.mock ? c.noKeywordsMuril : c.noMatched}</span>
                  )}
                </div>
              </div>
              <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                <p className="muted-label">{c.topAlternative}</p>
                <p className="mt-1 text-sm font-semibold text-ink">
                  {runnerUp ? `${runnerUp.label} · ${formatPercent(runnerUp.score, 1, lang)}` : "—"}
                </p>
                <p className="mt-0.5 text-[11px] text-muted">
                  {c.margin}: {runnerUp ? formatPercent(data.confidence - runnerUp.score, 1, lang) : "—"}
                </p>
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
            <ChartCard title={c.distribution} description={c.distributionDesc}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scores} layout="vertical" margin={{ top: 4, right: 24, bottom: 0, left: 12 }}>
                  <CartesianGrid horizontal={false} stroke={colors.grid} />
                  <XAxis
                    type="number"
                    domain={[0, 1]}
                    tickFormatter={(value) => `${Math.round(value * 100)}%`}
                    tick={{ fontSize: 11 }}
                    stroke={colors.axis}
                    height={X_TITLE_HEIGHT}
                    label={xTitle(pick(lang, "मॉडल की संभावना", "Model probability"), colors)}
                  />
                  <YAxis
                    type="category"
                    dataKey="label"
                    width={96}
                    tick={{ fontSize: 12 }}
                    stroke={colors.axis}
                    label={yTitle(pick(lang, "इरादा", "Intent"), colors)}
                  />
                  <Tooltip
                    content={<ChartTooltip valueFormatter={(value) => formatPercent(value, 1, lang)} />}
                    cursor={{ fill: colors.cursor }}
                  />
                  <Bar isAnimationActive={false} dataKey="score" name={c.score} radius={[0, 6, 6, 0]}>
                    {scores.map((entry, index) => (
                      <Cell
                        key={entry.intent}
                        fill={entry.intent === data.intent ? colors.palette[0] : colors.palette[(index + 2) % colors.palette.length]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <Card title={c.table} description={c.note}>
              <DataTable
                caption={c.table}
                rows={scores.map((score, index) => ({ ...score, id: score.intent, rank: index + 1 }))}
                columns={[
                  { key: "rank", header: c.rank, align: "right", className: "w-14" },
                  {
                    key: "label",
                    header: c.intent,
                    render: (row) => (
                      <span className={cn("font-medium", row.intent === data.intent && "text-brand-700 dark:text-brand-300")}>
                        {row.label}
                        {row.intent === data.intent && <span className="ml-2 text-[10px] uppercase">●</span>}
                      </span>
                    ),
                  },
                  {
                    key: "score",
                    header: c.score,
                    align: "right",
                    render: (row) => (
                      <div className="flex items-center justify-end gap-2">
                        <span className="hidden h-1.5 w-20 overflow-hidden rounded-full bg-surface-2 sm:block">
                          <span
                            className={cn(
                              "block h-full rounded-full",
                              row.intent === data.intent ? "bg-brand-500" : "bg-earth-400/70",
                            )}
                            style={{ width: `${Math.max(2, row.score * 100)}%` }}
                          />
                        </span>
                        <span className="tabular-nums">{formatPercent(row.score, 1, lang)}</span>
                      </div>
                    ),
                  },
                ]}
                dense
              />
              <div className="mt-4 flex flex-wrap gap-2">
                <Badge tone="harvest">
                  <Crosshair size={11} />
                  {c.multiIntent}
                </Badge>
                <Badge tone="neutral">
                  <Gauge size={11} />
                  {data.model === "muril" ? "MuRIL" : "TF-IDF + LR"}
                </Badge>
              </div>
            </Card>
          </div>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}

      <IntentMetrics lang={lang} />
    </>
  );
}
