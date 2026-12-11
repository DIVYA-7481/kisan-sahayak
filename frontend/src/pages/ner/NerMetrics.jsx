import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, Database, Gauge, Layers, Target } from "lucide-react";
import { nerMetrics } from "../../api/client";
import { useRequest } from "../../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../../lib/chartTheme.js";
import { formatDecimal, formatNumber } from "../../lib/format.js";
import Card from "../../components/Card.jsx";
import ChartCard from "../../components/ChartCard.jsx";
import StatTile from "../../components/StatTile.jsx";
import DataTable from "../../components/DataTable.jsx";
import ErrorBanner from "../../components/ErrorBanner.jsx";
import Loader from "../../components/Loader.jsx";
import ChartTooltip from "../../components/ChartTooltip.jsx";
import { SegmentedControl } from "../../components/controls.jsx";
import { labelName } from "./labels.js";

const COPY = {
  hi: {
    sentences: "एनोटेट वाक्य",
    split: (train, test) => `${train} train / ${test} test`,
    entities: "इकाइयाँ",
    micro: (name) => `${name} micro-F1`,
    pr: (p, r) => `P ${p} · R ${r}`,
    f1Title: "प्रति लेबल F1",
    f1Desc: "Exact-match इकाई स्तर (CoNLL नियम): सीमा और लेबल दोनों सही होने चाहिए।",
    tableTitle: "Precision / recall / F1",
    tableDesc: "Support = test set में उस लेबल की सही इकाइयाँ।",
    label: "लेबल",
    support: "Support",
    confusionTitle: "Confusion matrix",
    confusionDesc: "टोकन स्तर; पंक्तियाँ = सही लेबल, स्तंभ = अनुमानित। रंग पंक्ति के अनुपात से।",
    gold: "सही (gold) लेबल ↓",
    macro: "Macro-F1",
    tokenAcc: "टोकन सटीकता",
    silver: "Silver लेबल",
    transformerMissing: "Transformer मेट्रिक्स नहीं",
    loading: "मेट्रिक्स लोड हो रहे हैं…",
    error: "मेट्रिक्स उपलब्ध नहीं",
    trainedAt: "प्रशिक्षित",
  },
  en: {
    sentences: "Annotated sentences",
    split: (train, test) => `${train} train / ${test} test`,
    entities: "Entities",
    micro: (name) => `${name} micro-F1`,
    pr: (p, r) => `P ${p} · R ${r}`,
    f1Title: "F1 per label",
    f1Desc: "Exact-match entity level (CoNLL rule): both boundaries and label must be right.",
    tableTitle: "Precision / recall / F1",
    tableDesc: "Support = gold entities of that label in the test split.",
    label: "Label",
    support: "Support",
    confusionTitle: "Confusion matrix",
    confusionDesc: "Token level; rows are gold labels, columns are predictions. Shading is the row share.",
    gold: "Gold label ↓",
    macro: "Macro-F1",
    tokenAcc: "Token accuracy",
    silver: "Silver labels",
    transformerMissing: "No transformer metrics",
    loading: "Loading metrics…",
    error: "Metrics unavailable",
    trainedAt: "Trained",
  },
};

const MODEL_LABEL = { crf: "CRF", transformer: "Transformer" };

function ConfusionHeatmap({ confusion, lang, gold }) {
  const { labels, matrix } = confusion;
  return (
    <div className="overflow-x-auto">
      <table className="border-separate border-spacing-0.5 text-[11px]">
        <thead>
          <tr>
            <th />
            <th
              colSpan={labels.length}
              className="px-1 pb-1 text-center text-[11px] font-semibold uppercase tracking-wide text-muted"
            >
              {lang === "hi" ? "मॉडल का अनुमान →" : "Predicted label →"}
            </th>
          </tr>
          <tr>
            <th className="px-2 py-1 text-left font-normal text-muted">{gold}</th>
            {labels.map((label) => (
              <th key={label} className="px-1 py-1 font-semibold text-muted [writing-mode:vertical-rl] rotate-180">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => {
            const total = row.reduce((sum, value) => sum + value, 0);
            return (
              <tr key={labels[i]}>
                <th className="whitespace-nowrap px-2 py-1 text-left font-semibold text-ink">{labels[i]}</th>
                {row.map((value, j) => {
                  const share = total ? value / total : 0;
                  const diagonal = i === j;
                  return (
                    <td
                      key={labels[j]}
                      title={`${labels[i]} → ${labels[j]}: ${value} (${formatDecimal(share * 100, 1, lang)}%)`}
                      className="h-9 w-11 rounded text-center font-mono tabular-nums"
                      style={{
                        backgroundColor: value
                          ? diagonal
                            ? `rgba(47, 133, 90, ${0.15 + 0.75 * share})`
                            : `rgba(194, 107, 90, ${0.15 + 0.75 * share})`
                          : "transparent",
                        color: share > 0.55 ? "#fff" : undefined,
                      }}
                    >
                      {value || <span className="opacity-25">·</span>}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default function NerMetrics({ lang, theme }) {
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const { data, loading, error, execute } = useRequest(nerMetrics, { immediate: true });
  const [confusionModel, setConfusionModel] = useState("crf");

  if (loading && !data) return <Loader label={c.loading} />;
  if (error) return <ErrorBanner error={error} title={c.error} onRetry={() => execute().catch(() => {})} />;
  if (!data) return null;

  const models = data.models;
  const byModel = Object.fromEntries(models.map((model) => [model.model, model]));
  const labels = models[0]?.per_label.map((row) => row.label) ?? [];
  const chartData = labels.map((label) => ({
    name: label,
    ...Object.fromEntries(models.map((model) => [model.model, model.per_label.find((row) => row.label === label)?.f1 ?? 0])),
  }));
  const confusion = (byModel[confusionModel] ?? models[0])?.confusion;

  return (
    <div className="space-y-5">
      {(data.warning || data.transformer_error) && (
        <div className="flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/60 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
          <div className="min-w-0 space-y-1 text-xs leading-relaxed">
            {data.silver && <p className="font-semibold">{c.silver}</p>}
            {data.warning && <p>{data.warning}</p>}
            {data.transformer_error && (
              <p>
                <span className="font-semibold">{c.transformerMissing}:</span> {data.transformer_error}
              </p>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label={c.sentences}
          value={formatNumber(data.dataset.num_sentences, lang)}
          hint={c.split(data.dataset.train_sentences, data.dataset.test_sentences)}
          icon={Database}
        />
        <StatTile label={c.entities} value={formatNumber(data.dataset.num_entities, lang)} hint={`${labels.length} labels`} icon={Layers} tone="earth" />
        {["crf", "transformer"].map((key, i) =>
          byModel[key] ? (
            <StatTile
              key={key}
              label={c.micro(MODEL_LABEL[key])}
              value={formatDecimal(byModel[key].micro.f1, 3, lang)}
              hint={`${c.pr(formatDecimal(byModel[key].micro.precision, 2, lang), formatDecimal(byModel[key].micro.recall, 2, lang))} · ${c.macro} ${formatDecimal(byModel[key].macro_f1, 2, lang)}`}
              icon={i ? Target : Gauge}
              tone={i ? "violet" : "sky"}
            />
          ) : null,
        )}
      </div>

      <ChartCard title={c.f1Title} description={c.f1Desc} height={300}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
            <CartesianGrid vertical={false} stroke={colors.grid} />
            <XAxis
              dataKey="name"
              tick={{ fontSize: 10 }}
              stroke={colors.axis}
              interval={0}
              height={X_TITLE_HEIGHT}
              label={xTitle(pick(lang, "इकाई का प्रकार", "Entity type"), colors)}
            />
            <YAxis
              domain={[0, 1]}
              tick={{ fontSize: 11 }}
              stroke={colors.axis}
              label={yTitle(pick(lang, "F1 स्कोर (0-1)", "F1 score (0-1)"), colors)}
            />
            <Tooltip content={<ChartTooltip valueFormatter={(value) => formatDecimal(value, 3, lang)} />} cursor={{ fill: colors.cursor }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {models.map((model, i) => (
              <Bar
                key={model.model}
                isAnimationActive={false}
                dataKey={model.model}
                name={MODEL_LABEL[model.model]}
                fill={colors.palette[i === 0 ? 3 : 4]}
                radius={[4, 4, 0, 0]}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Card title={c.tableTitle} description={c.tableDesc}>
          <DataTable
            caption={c.tableTitle}
            rows={labels.map((label) => ({ id: label, label }))}
            columns={[
              {
                key: "label",
                header: c.label,
                render: (row) => (
                  <span>
                    <span className="font-semibold">{row.label}</span>
                    <span className="ml-1.5 text-[11px] text-muted">{labelName(row.label, lang)}</span>
                  </span>
                ),
              },
              {
                key: "support",
                header: c.support,
                align: "right",
                render: (row) => models[0].per_label.find((item) => item.label === row.label)?.support ?? 0,
              },
              ...models.flatMap((model) =>
                ["precision", "recall", "f1"].map((metric) => ({
                  key: `${model.model}-${metric}`,
                  header: `${MODEL_LABEL[model.model]} ${metric === "f1" ? "F1" : metric[0].toUpperCase()}`,
                  align: "right",
                  render: (row) => {
                    const value = model.per_label.find((item) => item.label === row.label)?.[metric] ?? 0;
                    return <span className={metric === "f1" ? "font-semibold" : "text-muted"}>{formatDecimal(value, 2, lang)}</span>;
                  },
                })),
              ),
            ]}
            dense
          />
          <div className="mt-3 flex flex-wrap gap-4 text-xs text-muted">
            {models.map((model) => (
              <span key={model.model}>
                {MODEL_LABEL[model.model]} · {c.tokenAcc}: <span className="font-semibold text-ink">{formatDecimal(model.token_accuracy, 3, lang)}</span>
              </span>
            ))}
            {data.trained_at && (
              <span className="ml-auto">
                {c.trainedAt}: {new Date(data.trained_at).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN")}
              </span>
            )}
          </div>
        </Card>

        <Card
          title={c.confusionTitle}
          description={c.confusionDesc}
          actions={
            models.length > 1 ? (
              <SegmentedControl
                ariaLabel={c.confusionTitle}
                size="sm"
                value={confusionModel}
                onChange={setConfusionModel}
                options={models.map((model) => ({ value: model.model, label: MODEL_LABEL[model.model] }))}
              />
            ) : null
          }
        >
          {confusion && <ConfusionHeatmap confusion={confusion} lang={lang} gold={c.gold} />}
        </Card>
      </div>
    </div>
  );
}
