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
import { Activity, BrainCircuit, Check, Gauge, RefreshCw, Sigma, Sparkles } from "lucide-react";
import { lmPerplexity } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme } from "../lib/chartTheme.js";
import { formatDecimal, formatNumber } from "../lib/format.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import StatTile from "../components/StatTile.jsx";
import ChartCard from "../components/ChartCard.jsx";
import DataTable from "../components/DataTable.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader, { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import { Field, SegmentedControl, Textarea } from "../components/controls.jsx";
import ChartTooltip from "../components/ChartTooltip.jsx";

const PAGE = getPage("lm");

const COPY = {
  hi: {
    title: "भाषा मॉडल",
    subtitle: "एक ही कृषि पाठ पर unigram से लेकर transformer तक की भविष्यवाणी क्षमता नापें और टोकन-स्तर की अनिश्चितता देखें।",
    input: "पाठ चुनें",
    inputDesc: "यह पाठ सभी चुने गए मॉडलों पर एक ही बार चलाया जाएगा।",
    text: "हिन्दी पाठ",
    models: "तुलना के लिए मॉडल",
    modelsHint: "कम से कम एक मॉडल चुनें",
    run: "Perplexity नापें",
    sample: "नमूना पाठ भरें",
    results: "मॉडल तुलना",
    resultsDesc: "Perplexity कम होना बेहतर है; transformer मान pseudo-perplexity हैं।",
    perplexity: "Perplexity",
    pseudo: "Pseudo-perplexity",
    model: "मॉडल",
    metric: "मापदंड",
    tokens: "टोकन",
    avgLog: "औसत log-prob",
    tokenTitle: "टोकन-स्तरीय surprisal",
    tokenDesc: "ऊँचा surprisal (nats) बताता है कि मॉडल उस टोकन पर अधिक चौंका।",
    tokenTable: "टोकन स्कोर",
    token: "टोकन",
    logProb: "log-prob",
    surprisal: "surprisal",
    activeModel: "विस्तार से देखें",
    note: "Pseudo-perplexity transformer के masked-language-model स्कोर से निकाली जाती है; इसे trigram perplexity के साथ सीधे नहीं जोड़ना चाहिए।",
    loading: "भाषा मॉडल स्कोर निकाले जा रहे हैं…",
    error: "भाषा मॉडल स्कोर नहीं मिले",
    best: "सबसे कम मान",
    nll: "प्रति-टोकन औसत",
  },
  en: {
    title: "Language models",
    subtitle: "Measure predictive quality from unigram to transformer models on the same agricultural passage, then inspect token-level uncertainty.",
    input: "Input passage",
    inputDesc: "The same passage is scored by every selected model.",
    text: "Hindi text",
    models: "Models to compare",
    modelsHint: "Pick at least one model",
    run: "Measure perplexity",
    sample: "Load sample text",
    results: "Model comparison",
    resultsDesc: "Lower perplexity is better; transformer values are pseudo-perplexity.",
    perplexity: "Perplexity",
    pseudo: "Pseudo-perplexity",
    model: "Model",
    metric: "Metric",
    tokens: "Tokens",
    avgLog: "Avg log-prob",
    tokenTitle: "Token-level surprisal",
    tokenDesc: "Higher surprisal (nats) means the model was more surprised by that token.",
    tokenTable: "Token scores",
    token: "Token",
    logProb: "log-prob",
    surprisal: "surprisal",
    activeModel: "Inspect model",
    note: "Pseudo-perplexity comes from a masked-language-model score and should not be compared directly with trigram perplexity.",
    loading: "Scoring language models…",
    error: "Could not score the models",
    best: "Lowest value",
    nll: "Average per token",
  },
};

const SAMPLE_TEXT =
  "गेहूं की फसल में पीला रतुआ रोग पत्तियों पर पीले रंग की धारियों के रूप में दिखाई देता है। " +
  "रोग बढ़ने पर पत्तियाँ सूख जाती हैं और उत्पादन कम हो जाता है। " +
  "किसान भाई समय पर फसल की जाँच करें और कृषि विशेषज्ञ की सलाह से उपयुक्त फफूंदनाशक का छिड़काव करें। " +
  "छिड़काव करते समय मास्क और दस्ताने पहनें तथा बच्चों और पशुओं को खेत से दूर रखें।";

const MODELS = [
  { value: "unigram", label: "Unigram" },
  { value: "bigram", label: "Bigram" },
  { value: "trigram", label: "Trigram" },
  { value: "muril", label: "MuRIL" },
  { value: "indicbert", label: "IndicBERT" },
];

const DEFAULT_MODELS = ["trigram", "muril"];

export default function LanguageModels() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [text, setText] = useState(SAMPLE_TEXT);
  const [models, setModels] = useState(DEFAULT_MODELS);
  const [activeModel, setActiveModel] = useState("trigram");
  const { data, loading, error, execute } = useRequest(lmPerplexity, {
    immediate: true,
    initialArgs: [{ text: SAMPLE_TEXT, models: DEFAULT_MODELS }],
  });

  const run = () => {
    if (!text.trim() || !models.length) return;
    execute({ text, models }).catch(() => {});
  };

  const toggleModel = (value) => {
    setModels((current) => {
      if (current.includes(value)) {
        return current.length === 1 ? current : current.filter((item) => item !== value);
      }
      return [...current, value];
    });
  };

  const submit = (event) => {
    event.preventDefault();
    run();
  };

  const results = data?.results ?? [];
  const activeResult = results.find((result) => result.model === activeModel) ?? results[0];
  const best = results.length ? results.reduce((lowest, item) => (item.perplexity < lowest.perplexity ? item : lowest)) : null;

  const comparisonData = results.map((result) => ({
    name: result.model,
    perplexity: result.perplexity,
    metric: result.metric,
  }));

  const tokenData = activeResult
    ? [...activeResult.token_scores]
        .slice(0, 24)
        .reverse()
        .map((score) => ({
          token: score.token,
          surprisal: Number((-score.log_prob).toFixed(3)),
          logProb: score.log_prob,
        }))
    : [];

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={run} disabled={loading}>
            {t("common.refresh")}
          </Button>
        }
      />

      <Card title={c.input} description={c.inputDesc} className="mb-5">
        <form onSubmit={submit} className="space-y-4">
          <Field label={c.text} htmlFor="lm-text">
            <Textarea
              id="lm-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              className="min-h-36"
              placeholder={SAMPLE_TEXT}
            />
          </Field>
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
            <Field label={c.models} hint={c.modelsHint}>
              <div className="flex flex-wrap gap-2">
                {MODELS.map((model) => {
                  const selected = models.includes(model.value);
                  return (
                    <button
                      key={model.value}
                      type="button"
                      onClick={() => toggleModel(model.value)}
                      aria-pressed={selected}
                      className={
                        selected
                          ? "inline-flex items-center gap-1.5 rounded-full border border-brand-300 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-800 dark:border-brand-700 dark:bg-brand-950/50 dark:text-brand-200"
                          : "inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-medium text-muted transition hover:border-brand-300 hover:text-ink"
                      }
                    >
                      {selected && <Check size={12} strokeWidth={3} />}
                      {model.label}
                    </button>
                  );
                })}
              </div>
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" size="sm" onClick={() => setText(SAMPLE_TEXT)}>
                {c.sample}
              </Button>
              <Button type="submit" icon={Gauge} disabled={loading || !text.trim() || !models.length}>
                {loading ? t("common.loading") : c.run}
              </Button>
            </div>
          </div>
        </form>
      </Card>

      {error && <ErrorBanner error={error} title={c.error} onRetry={run} className="mb-5" />}

      {loading && !data ? (
        <PageLoader label={c.loading} />
      ) : data ? (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {results.map((result, index) => (
              <StatTile
                key={result.model}
                label={MODELS.find((model) => model.value === result.model)?.label ?? result.model}
                value={formatDecimal(result.perplexity, 2, lang)}
                hint={`${result.metric === "pseudo_perplexity" ? c.pseudo : c.perplexity} · ${formatNumber(result.num_tokens, lang)} ${c.tokens}`}
                icon={index % 2 === 0 ? BrainCircuit : Activity}
                tone={["brand", "harvest", "earth", "sky", "violet"][index % 5]}
              />
            ))}
          </div>

          <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
            <ChartCard title={c.results} description={c.resultsDesc}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonData} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                  <CartesianGrid vertical={false} stroke={colors.grid} />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke={colors.axis} />
                  <YAxis tick={{ fontSize: 11 }} stroke={colors.axis} />
                  <Tooltip
                    content={
                      <ChartTooltip
                        valueFormatter={(value, item) =>
                          `${formatDecimal(value, 2, lang)} ${item?.payload?.metric === "pseudo_perplexity" ? c.pseudo : c.perplexity}`
                        }
                      />
                    }
                    cursor={{ fill: colors.cursor }}
                  />
                  <Bar isAnimationActive={false} dataKey="perplexity" name={c.perplexity} radius={[6, 6, 0, 0]}>
                    {comparisonData.map((entry, index) => (
                      <Cell key={entry.name} fill={colors.palette[index % colors.palette.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <Card title={c.activeModel} description={c.note}>
              <SegmentedControl
                ariaLabel={c.activeModel}
                value={activeResult?.model ?? ""}
                onChange={setActiveModel}
                options={results.map((result) => ({
                  value: result.model,
                  label: MODELS.find((model) => model.value === result.model)?.label ?? result.model,
                }))}
                className="mb-4 flex-wrap"
              />
              {activeResult && (
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                    <p className="muted-label">{c.metric}</p>
                    <p className="mt-1 text-sm font-semibold text-ink">
                      {activeResult.metric === "pseudo_perplexity" ? c.pseudo : c.perplexity}
                    </p>
                  </div>
                  <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                    <p className="muted-label">{c.avgLog}</p>
                    <p className="mt-1 font-mono text-sm font-semibold tabular-nums text-ink">
                      {formatDecimal(activeResult.avg_log_prob, 3, lang)}
                    </p>
                  </div>
                  <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                    <p className="muted-label">{c.tokens}</p>
                    <p className="mt-1 text-sm font-semibold tabular-nums text-ink">
                      {formatNumber(activeResult.num_tokens, lang)}
                    </p>
                  </div>
                  <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                    <p className="muted-label">{c.best}</p>
                    <p className="mt-1 text-sm font-semibold text-ink">
                      {best ? `${best.model} · ${formatDecimal(best.perplexity, 2, lang)}` : "—"}
                    </p>
                  </div>
                </div>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                <Badge tone="harvest">
                  <Sigma size={11} />
                  {activeResult?.metric === "pseudo_perplexity" ? c.pseudo : c.perplexity}
                </Badge>
                <Badge tone="brand">
                  <Sparkles size={11} />
                  {formatNumber(activeResult?.num_tokens ?? 0, lang)} {c.tokens}
                </Badge>
              </div>
            </Card>
          </div>

          {activeResult && (
            <ChartCard title={`${c.tokenTitle} · ${activeResult.model}`} description={c.tokenDesc} height={Math.max(280, tokenData.length * 26)}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={tokenData} layout="vertical" margin={{ top: 4, right: 24, bottom: 0, left: 8 }}>
                  <CartesianGrid horizontal={false} stroke={colors.grid} />
                  <XAxis type="number" tick={{ fontSize: 11 }} stroke={colors.axis} />
                  <YAxis type="category" dataKey="token" width={120} tick={{ fontSize: 12 }} stroke={colors.axis} />
                  <Tooltip
                    content={<ChartTooltip valueFormatter={(value) => `${formatDecimal(value, 3, lang)} nats`} />}
                    cursor={{ fill: colors.cursor }}
                  />
                  <Bar isAnimationActive={false} dataKey="surprisal" name={c.surprisal} fill={colors.palette[1]} radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          )}

          <Card title={c.tokenTable} description={c.tokenDesc}>
            <div className="max-h-80 overflow-y-auto">
              <DataTable
                caption={c.tokenTable}
                rows={(activeResult?.token_scores ?? []).map((score, index) => ({
                  ...score,
                  id: `${index}-${score.token}`,
                  surprisal: -score.log_prob,
                }))}
                columns={[
                  { key: "token", header: c.token, render: (row) => <span className="font-medium">{row.token}</span> },
                  {
                    key: "logProb",
                    header: c.logProb,
                    align: "right",
                    render: (row) => <span className="font-mono text-xs">{formatDecimal(row.log_prob, 3, lang)}</span>,
                  },
                  {
                    key: "surprisal",
                    header: c.surprisal,
                    align: "right",
                    render: (row) => <span className="font-mono text-xs">{formatDecimal(row.surprisal, 3, lang)}</span>,
                  },
                ]}
                dense
              />
            </div>
          </Card>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}
    </>
  );
}
