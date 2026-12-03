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
import {
  AlertTriangle,
  Award,
  FileWarning,
  FlaskConical,
  Gauge,
  RefreshCw,
  Search,
  Tags,
  Target,
  TrendingUp,
} from "lucide-react";
import { evaluationSummary } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme } from "../lib/chartTheme.js";
import { formatDate, formatDecimal, formatNumber, formatPercent } from "../lib/format.js";
import { cn } from "../lib/cn.js";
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
import ChartTooltip from "../components/ChartTooltip.jsx";

const PAGE = getPage("evaluation");

const COPY = {
  hi: {
    title: "मूल्यांकन रिपोर्ट",
    subtitle: "इरादा, NER, रिट्रीवल और भाषा मॉडल के नमूना मेट्रिक्स, बेसलाइन से तुलना, confusion matrix और विफलता उदाहरण।",
    summary: "कार्यकारी सारांश",
    summaryDesc: "यह रिपोर्ट UI प्रदर्शन के लिए नमूना संख्याएँ दिखाती है, किसी प्रशिक्षित मॉडल का वास्तविक मापन नहीं।",
    datasets: "मूल्यांकन दस्तावेज़",
    metrics: "मुख्य मेट्रिक्स",
    metricTable: "सभी मेट्रिक्स",
    metricTableDesc: "हर मेट्रिक का मान, बेसलाइन और सापेक्ष सुधार।",
    improvement: "बेसलाइन पर सापेक्ष सुधार",
    improvementDesc: "सकारात्मक मान बेहतर प्रदर्शन दर्शाता है; perplexity के लिए कम मान बेहतर है।",
    confusion: "इरादा confusion matrix",
    confusionDesc: "पंक्ति = वास्तविक वर्ग, स्तंभ = अनुमानित वर्ग। गहरा रंग अधिक संख्या।",
    errors: "विफलता उदाहरण",
    errorsDesc: "नमूना त्रुटियाँ जो अगले iteration में देखनी चाहिए।",
    generated: "रिपोर्ट तैयार",
    task: "कार्य",
    metric: "मेट्रिक",
    value: "मान",
    baseline: "बेसलाइन",
    delta: "सुधार",
    note: "नोट",
    input: "इनपुट",
    expected: "अपेक्षित",
    predicted: "अनुमानित",
    actual: "वास्तविक",
    total: "कुल",
    sampleBadge: "नमूना मूल्यांकन",
    accuracy: "सटीकता",
    nerF1: "इकाई-स्तरीय F1",
    retrievalMrr: "MRR@5",
    lmPpl: "ट्राइग्राम perplexity",
    loading: "मूल्यांकन रिपोर्ट लोड हो रही है…",
    error: "मूल्यांकन रिपोर्ट नहीं मिली",
    noExamples: "इस रिपोर्ट में कोई त्रुटि उदाहरण नहीं है।",
    tasks: {
      intent: "इरादा",
      ner: "NER",
      retrieval: "रिट्रीवल",
      lm: "भाषा मॉडल",
      summarize: "सारांश",
    },
    intents: {
      disease: "रोग",
      price: "मंडी भाव",
      scheme: "योजना",
      weather: "मौसम",
      general: "सामान्य",
    },
  },
  en: {
    title: "Evaluation report",
    subtitle: "Sample metrics for intent, NER, retrieval and language models, with baseline comparisons, a confusion matrix and failure examples.",
    summary: "Executive summary",
    summaryDesc: "This report shows sample numbers for UI demonstration, not measurements of a trained model.",
    datasets: "Evaluation datasets",
    metrics: "Headline metrics",
    metricTable: "All metrics",
    metricTableDesc: "Value, baseline and relative improvement for every metric.",
    improvement: "Relative improvement over baseline",
    improvementDesc: "Positive values mean better performance; lower is better for perplexity.",
    confusion: "Intent confusion matrix",
    confusionDesc: "Rows are true classes, columns are predicted classes. Darker cells mean more examples.",
    errors: "Failure examples",
    errorsDesc: "Sample errors worth revisiting in the next iteration.",
    generated: "Report generated",
    task: "Task",
    metric: "Metric",
    value: "Value",
    baseline: "Baseline",
    delta: "Gain",
    note: "Note",
    input: "Input",
    expected: "Expected",
    predicted: "Predicted",
    actual: "True",
    total: "Total",
    sampleBadge: "Sample evaluation",
    accuracy: "Accuracy",
    nerF1: "Entity-level F1",
    retrievalMrr: "MRR@5",
    lmPpl: "Trigram perplexity",
    loading: "Loading evaluation report…",
    error: "Could not load the evaluation report",
    noExamples: "This report has no error examples.",
    tasks: {
      intent: "Intent",
      ner: "NER",
      retrieval: "Retrieval",
      lm: "Language model",
      summarize: "Summarise",
    },
    intents: {
      disease: "Disease",
      price: "Mandi price",
      scheme: "Scheme",
      weather: "Weather",
      general: "General",
    },
  },
};

const TASK_TONES = {
  intent: "brand",
  ner: "sky",
  retrieval: "harvest",
  lm: "earth",
  summarize: "violet",
};

export default function EvaluationReport() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const { data, loading, error, execute } = useRequest(evaluationSummary, {
    immediate: true,
    initialArgs: [{ include_examples: true }],
  });

  const run = () => {
    execute({ include_examples: true }).catch(() => {});
  };

  const metricLabel = (metric) => (lang === "hi" ? metric.name_hi : metric.name_en);
  const noteLabel = (metric) => (lang === "hi" ? metric.note_hi : metric.note_en) ?? "";

  const formatMetric = (metric, value = metric.value) => {
    if (value === null || value === undefined) return "—";
    return metric.unit === "ppl" ? formatDecimal(value, 1, lang) : formatPercent(value, 1, lang);
  };

  const improvement = (metric) => {
    if (metric.baseline === null || metric.baseline === undefined) return null;
    const difference = metric.higher_is_better ? metric.value - metric.baseline : metric.baseline - metric.value;
    return difference / Math.abs(metric.baseline);
  };

  const improvementData = data
    ? data.metrics
        .filter((metric) => metric.baseline !== null && metric.baseline !== undefined)
        .map((metric) => ({
          name: metricLabel(metric),
          improvement: Number(((improvement(metric) ?? 0) * 100).toFixed(2)),
          task: metric.task,
        }))
    : [];

  const keyMetric = (task, name) =>
    data?.metrics.find((metric) => metric.task === task && (!name || metric.name_en === name));

  const intentAccuracy = keyMetric("intent", "Accuracy");
  const nerF1 = keyMetric("ner", "Entity-level F1");
  const retrievalMrr = keyMetric("retrieval", "MRR@5");
  const lmPpl = keyMetric("lm", "Trigram perplexity");

  const matrixMax = data
    ? Math.max(...data.confusion.matrix.flatMap((row) => row), 1)
    : 1;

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

      {error && <ErrorBanner error={error} title={c.error} onRetry={run} className="mb-5" />}

      {loading && !data ? (
        <PageLoader label={c.loading} />
      ) : data ? (
        <div className="space-y-5">
          <Card
            title={c.summary}
            description={c.summaryDesc}
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="harvest">
                  <FlaskConical size={11} />
                  {c.sampleBadge}
                </Badge>
                <Badge tone="neutral">
                  {c.generated}: {formatDate(data.generated_at, lang)}
                </Badge>
              </div>
            }
          >
            <p className="text-[15px] leading-relaxed text-ink">{lang === "hi" ? data.summary_hi : data.summary_en}</p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
              {data.datasets.map((dataset) => (
                <div key={dataset.key} className="rounded-xl border border-line bg-surface-2/40 p-3">
                  <p className="muted-label">{lang === "hi" ? dataset.label_hi : dataset.label_en}</p>
                  <p className="mt-1 text-lg font-bold tabular-nums text-ink">
                    {formatNumber(dataset.num_examples, lang)}
                  </p>
                </div>
              ))}
            </div>
          </Card>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              label={c.accuracy}
              value={intentAccuracy ? formatMetric(intentAccuracy) : "—"}
              hint={intentAccuracy ? `${c.baseline}: ${formatMetric(intentAccuracy, intentAccuracy.baseline)}` : c.task}
              icon={Target}
            />
            <StatTile
              label={c.nerF1}
              value={nerF1 ? formatMetric(nerF1) : "—"}
              hint={nerF1 ? `${c.baseline}: ${formatMetric(nerF1, nerF1.baseline)}` : c.task}
              icon={Tags}
              tone="sky"
            />
            <StatTile
              label={c.retrievalMrr}
              value={retrievalMrr ? formatMetric(retrievalMrr) : "—"}
              hint={retrievalMrr ? `${c.baseline}: ${formatMetric(retrievalMrr, retrievalMrr.baseline)}` : c.task}
              icon={Search}
              tone="harvest"
            />
            <StatTile
              label={c.lmPpl}
              value={lmPpl ? formatMetric(lmPpl) : "—"}
              hint={lmPpl ? `${c.baseline}: ${formatMetric(lmPpl, lmPpl.baseline)} · ${c.metric}` : c.task}
              icon={Gauge}
              tone="earth"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
            <ChartCard title={c.improvement} description={c.improvementDesc} height={Math.max(280, improvementData.length * 42)}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={improvementData} layout="vertical" margin={{ top: 4, right: 30, bottom: 0, left: 8 }}>
                  <CartesianGrid horizontal={false} stroke={colors.grid} />
                  <XAxis
                    type="number"
                    tickFormatter={(value) => `${value}%`}
                    tick={{ fontSize: 11 }}
                    stroke={colors.axis}
                  />
                  <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11 }} stroke={colors.axis} />
                  <Tooltip
                    content={<ChartTooltip valueFormatter={(value) => `${formatDecimal(value, 1, lang)}%`} />}
                    cursor={{ fill: colors.cursor }}
                  />
                  <Bar isAnimationActive={false} dataKey="improvement" name={c.delta} radius={[0, 6, 6, 0]}>
                    {improvementData.map((entry, index) => (
                      <Cell
                        key={`${entry.name}-${index}`}
                        fill={entry.improvement >= 0 ? colors.palette[index % colors.palette.length] : "#c26b5a"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <Card title={c.metrics} description={c.metricTableDesc}>
              <div className="space-y-3">
                {data.metrics.map((metric) => {
                  const gain = improvement(metric);
                  return (
                    <div key={`${metric.task}-${metric.name_en}`} className="rounded-xl border border-line bg-surface-2/40 p-3">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone={TASK_TONES[metric.task] ?? "neutral"}>{c.tasks[metric.task] ?? metric.task}</Badge>
                            {!metric.higher_is_better && <Badge tone="earth">↓ {c.baseline}</Badge>}
                          </div>
                          <p className="mt-1.5 text-sm font-semibold text-ink">{metricLabel(metric)}</p>
                          <p className="mt-0.5 text-[11px] leading-relaxed text-muted">{noteLabel(metric)}</p>
                        </div>
                        <div className="text-right">
                          <p className="text-lg font-bold tabular-nums text-ink">{formatMetric(metric)}</p>
                          <p className="text-[11px] text-muted">
                            {c.baseline}: {formatMetric(metric, metric.baseline)}
                          </p>
                          {gain !== null && (
                            <p
                              className={cn(
                                "mt-1 text-[11px] font-semibold",
                                gain >= 0 ? "text-brand-700 dark:text-brand-300" : "text-red-700 dark:text-red-300",
                              )}
                            >
                              {gain >= 0 ? "+" : ""}
                              {formatPercent(gain, 1, lang)}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>

          <Card title={c.metricTable} description={c.metricTableDesc}>
            <DataTable
              caption={c.metricTable}
              rows={data.metrics.map((metric, index) => ({ ...metric, id: `${metric.task}-${metric.name_en}-${index}` }))}
              columns={[
                {
                  key: "task",
                  header: c.task,
                  render: (row) => <Badge tone={TASK_TONES[row.task] ?? "neutral"}>{c.tasks[row.task] ?? row.task}</Badge>,
                },
                {
                  key: "name",
                  header: c.metric,
                  render: (row) => <span className="font-medium">{metricLabel(row)}</span>,
                },
                {
                  key: "value",
                  header: c.value,
                  align: "right",
                  render: (row) => <span className="font-semibold tabular-nums">{formatMetric(row)}</span>,
                },
                {
                  key: "baseline",
                  header: c.baseline,
                  align: "right",
                  render: (row) => <span className="tabular-nums text-muted">{formatMetric(row, row.baseline)}</span>,
                },
                {
                  key: "gain",
                  header: c.delta,
                  align: "right",
                  render: (row) => {
                    const gain = improvement(row);
                    if (gain === null) return "—";
                    return (
                      <span className={cn("font-semibold tabular-nums", gain >= 0 ? "text-brand-700 dark:text-brand-300" : "text-red-700 dark:text-red-300")}>
                        {gain >= 0 ? "+" : ""}
                        {formatPercent(gain, 1, lang)}
                      </span>
                    );
                  },
                },
              ]}
              dense
            />
          </Card>

          <div className="grid gap-5 lg:grid-cols-[1fr_1.2fr]">
            <Card title={c.confusion} description={c.confusionDesc}>
              <div className="overflow-x-auto rounded-xl border border-line">
                <table className="min-w-full text-sm">
                  <thead>
                    <tr className="table-head">
                      <th scope="col" className="px-3 py-2 text-left">
                        {c.actual}
                      </th>
                      {data.confusion.labels.map((label) => (
                        <th key={label} scope="col" className="px-3 py-2 text-center">
                          {c.intents[label] ?? label}
                        </th>
                      ))}
                      <th scope="col" className="px-3 py-2 text-right">
                        {c.total}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.confusion.matrix.map((row, rowIndex) => {
                      const rowTotal = row.reduce((sum, value) => sum + value, 0);
                      return (
                        <tr key={data.confusion.labels[rowIndex]}>
                          <th scope="row" className="whitespace-nowrap px-3 py-2 text-left font-medium text-ink">
                            {c.intents[data.confusion.labels[rowIndex]] ?? data.confusion.labels[rowIndex]}
                          </th>
                          {row.map((value, columnIndex) => {
                            const ratio = value / matrixMax;
                            return (
                              <td
                                key={`${rowIndex}-${columnIndex}`}
                                className="px-3 py-2 text-center font-semibold tabular-nums"
                                style={{
                                  backgroundColor: `rgba(47, 133, 90, ${0.06 + ratio * 0.78})`,
                                  color: ratio > 0.5 ? "#ffffff" : undefined,
                                }}
                              >
                                {formatNumber(value, lang)}
                              </td>
                            );
                          })}
                          <td className="px-3 py-2 text-right font-semibold tabular-nums text-muted">
                            {formatNumber(rowTotal, lang)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card title={c.errors} description={c.errorsDesc}>
              {data.error_examples.length ? (
                <div className="space-y-3">
                  {data.error_examples.map((example, index) => (
                    <article key={`${example.task}-${index}`} className="rounded-xl border border-line bg-surface-2/30 p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge tone={TASK_TONES[example.task] ?? "neutral"}>
                          {c.tasks[example.task] ?? example.task}
                        </Badge>
                        <AlertTriangle size={14} className="text-harvest-600" />
                      </div>
                      <p className="mt-2 text-sm font-medium leading-relaxed text-ink">{example.input}</p>
                      <div className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
                        <div className="rounded-lg border border-brand-200/70 bg-brand-50/50 p-2 dark:border-brand-800/60 dark:bg-brand-950/30">
                          <p className="muted-label">{c.expected}</p>
                          <p className="mt-0.5 text-ink">{example.expected}</p>
                        </div>
                        <div className="rounded-lg border border-red-200/70 bg-red-50/50 p-2 dark:border-red-900/60 dark:bg-red-950/30">
                          <p className="muted-label">{c.predicted}</p>
                          <p className="mt-0.5 text-ink">{example.predicted}</p>
                        </div>
                      </div>
                      <p className="mt-2 text-[11px] leading-relaxed text-muted">
                        {lang === "hi" ? example.note_hi : example.note_en}
                      </p>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="flex items-center gap-2 rounded-xl border border-dashed border-line px-4 py-8 text-sm text-muted">
                  <FileWarning size={17} />
                  {c.noExamples}
                </div>
              )}
            </Card>
          </div>

          <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-harvest-200 bg-harvest-50/70 px-4 py-3 text-xs text-harvest-900 dark:border-harvest-800/60 dark:bg-harvest-950/30 dark:text-harvest-100">
            <Award size={15} />
            <span>{c.summaryDesc}</span>
            <span className="ml-auto inline-flex items-center gap-1 font-mono text-[10px]">
              <TrendingUp size={12} />
              {data.mock ? "MOCK" : "REAL"} · {formatDate(data.generated_at, lang)}
            </span>
          </div>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}
    </>
  );
}
