import { useState } from "react";
import { AlertTriangle, CheckCircle2, Database, Gauge, Target } from "lucide-react";
import { intentMetrics } from "../../api/client";
import { useRequest } from "../../hooks/useRequest.js";
import { formatDecimal, formatNumber, formatPercent } from "../../lib/format.js";
import Badge from "../../components/Badge.jsx";
import Card from "../../components/Card.jsx";
import ConfusionHeatmap from "../../components/ConfusionHeatmap.jsx";
import DataTable from "../../components/DataTable.jsx";
import ErrorBanner from "../../components/ErrorBanner.jsx";
import Loader from "../../components/Loader.jsx";
import StatTile from "../../components/StatTile.jsx";
import EmptyState from "../../components/EmptyState.jsx";
import { SegmentedControl } from "../../components/controls.jsx";
import { INTENT_LABELS, STYLE_LABELS } from "./labels.js";

const COPY = {
  hi: {
    loading: "मेट्रिक्स लोड हो रहे हैं…",
    error: "मेट्रिक्स उपलब्ध नहीं",
    examples: "कुल प्रश्न",
    split: (train, test) => `${train} प्रशिक्षण / ${test} परीक्षण`,
    styles: "भाषा-शैली",
    tableTitle: "मॉडल की तुलना",
    tableDesc: "एक ही स्तरीकृत (stratified) परीक्षण सेट पर। CV = पूरे डेटा पर 5-फ़ोल्ड क्रॉस-वैलिडेशन (सिर्फ़ बेसलाइन)।",
    model: "मॉडल",
    accuracy: "सटीकता",
    macroF1: "Macro-F1",
    cv: "CV सटीकता",
    errors: "गलतियाँ",
    perClassTitle: "प्रति इरादा precision / recall / F1",
    intent: "इरादा",
    support: "Support",
    confusionTitle: "Confusion matrix",
    confusionDesc: "पंक्ति = सही इरादा, स्तंभ = अनुमानित। रंग पंक्ति के अनुपात से।",
    gold: "सही ↓ / अनुमानित →",
    misTitle: "गलत वर्गीकृत उदाहरण",
    misDesc: "परीक्षण सेट के वे प्रश्न जिन पर चुना गया मॉडल चूका।",
    noErrors: "परीक्षण सेट में कोई गलती नहीं",
    noErrorsDesc: "यह इस छोटे सेट की सीमा भी हो सकती है; कठिन प्रश्न जोड़कर दोबारा प्रशिक्षित करें।",
    expected: "सही",
    predicted: "अनुमानित",
    transformerMissing: "Transformer मेट्रिक्स नहीं",
    trainedAt: "प्रशिक्षित",
    sectionTitle: "मॉडल मूल्यांकन",
  },
  en: {
    loading: "Loading metrics…",
    error: "Metrics unavailable",
    examples: "Queries",
    split: (train, test) => `${train} train / ${test} test`,
    styles: "Script styles",
    tableTitle: "Model comparison",
    tableDesc: "Both models on the same stratified test split. CV = 5-fold cross-validation over all queries (baseline only).",
    model: "Model",
    accuracy: "Accuracy",
    macroF1: "Macro-F1",
    cv: "CV accuracy",
    errors: "Errors",
    perClassTitle: "Precision / recall / F1 per intent",
    intent: "Intent",
    support: "Support",
    confusionTitle: "Confusion matrix",
    confusionDesc: "Rows are the true intent, columns the prediction. Shading is the share of the row.",
    gold: "true ↓ / predicted →",
    misTitle: "Misclassified examples",
    misDesc: "Test-set queries the selected model got wrong.",
    noErrors: "No errors on the test set",
    noErrorsDesc: "This can also be a limit of the small set; add harder queries and retrain.",
    expected: "true",
    predicted: "predicted",
    transformerMissing: "No transformer metrics",
    trainedAt: "Trained",
    sectionTitle: "Model evaluation",
  },
};

const SHORT_NAME = { tfidf_lr: "TF-IDF + LR", muril: "MuRIL" };

export default function IntentMetrics({ lang }) {
  const c = COPY[lang];
  const names = INTENT_LABELS[lang];
  const styleNames = STYLE_LABELS[lang];
  const { data, loading, error, execute } = useRequest(intentMetrics, { immediate: true });
  const [selected, setSelected] = useState("muril");

  if (loading && !data) return <Loader label={c.loading} />;
  if (error) return <ErrorBanner error={error} title={c.error} onRetry={() => execute().catch(() => {})} />;
  if (!data) return null;

  const models = data.models;
  const active = models.find((model) => model.model === selected) ?? models[0];
  const dataset = data.dataset;
  const intents = active.per_class.map((row) => row.label);

  return (
    <section className="mt-8 space-y-5" aria-label={c.sectionTitle}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-xl font-bold text-ink">{c.sectionTitle}</h2>
        <div className="flex items-center gap-2">
          {data.mock && <Badge tone="harvest">mock</Badge>}
          {models.length > 1 && (
            <SegmentedControl
              ariaLabel={c.model}
              size="sm"
              value={active.model}
              onChange={setSelected}
              options={models.map((model) => ({ value: model.model, label: SHORT_NAME[model.model] }))}
            />
          )}
        </div>
      </div>

      {(data.warning || data.transformer_error) && (
        <div className="flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/60 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
          <div className="min-w-0 space-y-1 text-xs leading-relaxed">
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
          label={c.examples}
          value={formatNumber(dataset.num_examples, lang)}
          hint={c.split(dataset.train_examples, dataset.test_examples)}
          icon={Database}
        />
        <StatTile
          label={c.styles}
          value={Object.keys(dataset.style_counts).length}
          hint={Object.entries(dataset.style_counts).map(([style, count]) => `${styleNames[style] ?? style} ${count}`).join(" · ")}
          icon={Target}
          tone="earth"
        />
        {models.map((model, i) => (
          <StatTile
            key={model.model}
            label={`${SHORT_NAME[model.model]} ${c.accuracy.toLowerCase()}`}
            value={formatPercent(model.accuracy, 1, lang)}
            hint={`${c.macroF1} ${formatDecimal(model.macro_f1, 3, lang)}`}
            icon={Gauge}
            tone={i ? "violet" : "sky"}
          />
        ))}
      </div>

      <Card title={c.tableTitle} description={c.tableDesc}>
        <DataTable
          caption={c.tableTitle}
          rows={models.map((model) => ({ ...model, id: model.model }))}
          dense
          columns={[
            {
              key: "model",
              header: c.model,
              render: (row) => (
                <span>
                  <span className="font-semibold">{SHORT_NAME[row.model]}</span>
                  <span className="ml-1.5 text-[11px] text-muted">{row.model_name}</span>
                </span>
              ),
            },
            { key: "accuracy", header: c.accuracy, align: "right", render: (row) => formatPercent(row.accuracy, 1, lang) },
            { key: "macro_f1", header: c.macroF1, align: "right", render: (row) => formatDecimal(row.macro_f1, 3, lang) },
            {
              key: "cv",
              header: c.cv,
              align: "right",
              render: (row) =>
                row.cross_validation
                  ? `${formatPercent(row.cross_validation.accuracy_mean, 1, lang)} ± ${formatDecimal(row.cross_validation.accuracy_std * 100, 1, lang)}`
                  : "—",
            },
            ...Object.keys(dataset.style_counts).map((style) => ({
              key: `style-${style}`,
              header: styleNames[style] ?? style,
              align: "right",
              render: (row) => (style in row.accuracy_by_style ? formatPercent(row.accuracy_by_style[style], 0, lang) : "—"),
            })),
            { key: "errors", header: c.errors, align: "right", render: (row) => `${row.misclassified.length}/${dataset.test_examples}` },
          ]}
        />
      </Card>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card title={c.confusionTitle} description={c.confusionDesc}>
          <ConfusionHeatmap confusion={active.confusion} lang={lang} corner={c.gold} formatLabel={(label) => names[label] ?? label} />
        </Card>

        <Card title={c.perClassTitle}>
          <DataTable
            caption={c.perClassTitle}
            rows={intents.map((label) => ({ id: label, label }))}
            dense
            columns={[
              { key: "label", header: c.intent, render: (row) => <span className="font-semibold">{names[row.label]}</span> },
              {
                key: "support",
                header: c.support,
                align: "right",
                render: (row) => active.per_class.find((item) => item.label === row.label)?.support ?? 0,
              },
              ...["precision", "recall", "f1"].map((metric) => ({
                key: metric,
                header: metric === "f1" ? "F1" : metric[0].toUpperCase(),
                align: "right",
                render: (row) => {
                  const value = active.per_class.find((item) => item.label === row.label)?.[metric] ?? 0;
                  return <span className={metric === "f1" ? "font-semibold" : "text-muted"}>{formatDecimal(value, 2, lang)}</span>;
                },
              })),
            ]}
          />
        </Card>
      </div>

      <Card
        title={`${c.misTitle} (${active.misclassified.length})`}
        description={`${c.misDesc} ${SHORT_NAME[active.model]}`}
      >
        {active.misclassified.length ? (
          <ul className="divide-y divide-line">
            {active.misclassified.map((item) => (
              <li key={item.text} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
                <p className="min-w-0 flex-1 text-sm text-ink">{item.text}</p>
                <div className="flex shrink-0 flex-wrap items-center gap-1.5 text-xs">
                  <Badge tone="brand">
                    {c.expected}: {names[item.expected]}
                  </Badge>
                  <Badge tone="red">
                    {c.predicted}: {names[item.predicted]} · {formatPercent(item.confidence, 0, lang)}
                  </Badge>
                  <Badge tone="neutral">{styleNames[item.style]}</Badge>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState icon={CheckCircle2} compact title={c.noErrors} description={c.noErrorsDesc} />
        )}
      </Card>

      {data.trained_at && (
        <p className="text-right text-xs text-muted">
          {c.trainedAt}: {new Date(data.trained_at).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN")}
        </p>
      )}
    </section>
  );
}
