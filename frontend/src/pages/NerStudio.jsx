import { useState } from "react";
import { Braces, Highlighter, RefreshCw, ScanText, Tags } from "lucide-react";
import { nerPredict } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { formatDecimal, formatNumber } from "../lib/format.js";
import { cn } from "../lib/cn.js";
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
import { ExampleChips, Field, SegmentedControl, Textarea } from "../components/controls.jsx";

const PAGE = getPage("ner");

const COPY = {
  hi: {
    title: "NER स्टूडियो",
    subtitle: "कृषि वाक्यों में फसल, रोग, लक्षण, पौधे के भाग, कीटनाशक, उर्वरक और स्थान की पहचान करें।",
    input: "वाक्य लिखें",
    inputDesc: "ऑफ़सेट सामान्यीकृत पाठ पर लौटाए जाते हैं, इसलिए हाइलाइट सटीक रहता है।",
    text: "हिन्दी वाक्य",
    model: "NER मॉडल",
    run: "इकाइयाँ पहचानें",
    examples: "उदाहरण",
    highlighted: "हाइलाइट किया गया पाठ",
    highlightedDesc: "रंग के अनुसार इकाई प्रकार; माउस ले जाने पर लेबल और स्कोर दिखेगा।",
    entities: "मिली इकाइयाँ",
    entity: "इकाई",
    entityCount: "इकाइयों की संख्या",
    tokens: "टोकन",
    modelLabel: "मॉडल",
    avgScore: "औसत स्कोर",
    label: "लेबल",
    span: "स्थान",
    score: "स्कोर",
    tokenTable: "टोकन और BIO टैग",
    tokenTableDesc: "B- शुरुआत, I- भीतर, O- कोई इकाई नहीं।",
    noEntities: "कोई इकाई नहीं मिली",
    noEntitiesDesc: "वाक्य में नमूना gazetteer से मेल खाता कोई कृषि शब्द नहीं था। दूसरा उदाहरण आज़माएँ।",
    legend: "लेबल रंग",
    note: "यह नियम-आधारित नमूना NER है; वास्तविक CRF/MuRIL मॉडल बाद में इसी contract पर जुड़ेगा।",
    loading: "इकाइयाँ पहचानी जा रही हैं…",
    error: "NER परिणाम नहीं मिले",
  },
  en: {
    title: "NER studio",
    subtitle: "Find crops, diseases, symptoms, plant parts, pesticides, fertilisers and locations in agricultural sentences.",
    input: "Enter a sentence",
    inputDesc: "Offsets refer to the normalised text, so the highlight stays exact.",
    text: "Hindi sentence",
    model: "NER model",
    run: "Detect entities",
    examples: "Examples",
    highlighted: "Highlighted text",
    highlightedDesc: "Colours mark entity types; hover to see the label and score.",
    entities: "Detected entities",
    entity: "Entity",
    entityCount: "Entity count",
    tokens: "Tokens",
    modelLabel: "Model",
    avgScore: "Average score",
    label: "Label",
    span: "Span",
    score: "Score",
    tokenTable: "Tokens and BIO tags",
    tokenTableDesc: "B- begins, I- continues, O- outside any entity.",
    noEntities: "No entities found",
    noEntitiesDesc: "No agricultural term from the sample gazetteer matched this sentence. Try another example.",
    legend: "Label colours",
    note: "This is a rule-based sample NER; a real CRF/MuRIL model can later plug into the same contract.",
    loading: "Detecting entities…",
    error: "Could not run NER",
  },
};

const MODELS = [
  { value: "crf", label: "CRF" },
  { value: "muril", label: "MuRIL" },
];

const EXAMPLES = [
  "गेहूं की पत्तियों पर पीले धब्बे दिख रहे हैं और माहू कीट भी लगा है। किसान भाई यूरिया की मात्रा कम करें और सिंचाई सुबह के समय करें।",
  "टमाटर में पछेती झुलसा रोग के कारण पत्तियाँ सूख रही हैं; कृषि विज्ञान केंद्र, करनाल से सलाह लें।",
  "धान की फसल में भूरे रंग के कीड़े लगे हैं, खेत में पानी कम करें और नीम तेल का छिड़काव करें।",
];

const INITIAL_TEXT = EXAMPLES[0];

const LABEL_STYLES = {
  CROP: "border-brand-300 bg-brand-100 text-brand-950 dark:border-brand-700 dark:bg-brand-900/60 dark:text-brand-100",
  DISEASE: "border-red-300 bg-red-100 text-red-950 dark:border-red-800 dark:bg-red-950/70 dark:text-red-100",
  SYMPTOM: "border-harvest-300 bg-harvest-100 text-harvest-950 dark:border-harvest-700 dark:bg-harvest-950/70 dark:text-harvest-100",
  PLANT_PART: "border-sky-300 bg-sky-100 text-sky-950 dark:border-sky-800 dark:bg-sky-950/70 dark:text-sky-100",
  PESTICIDE: "border-violet-300 bg-violet-100 text-violet-950 dark:border-violet-800 dark:bg-violet-950/70 dark:text-violet-100",
  FERTILIZER: "border-earth-300 bg-earth-100 text-earth-950 dark:border-earth-700 dark:bg-earth-950/70 dark:text-earth-100",
  LOCATION: "border-teal-300 bg-teal-100 text-teal-950 dark:border-teal-800 dark:bg-teal-950/70 dark:text-teal-100",
};

const LABEL_TONES = {
  CROP: "brand",
  DISEASE: "red",
  SYMPTOM: "harvest",
  PLANT_PART: "sky",
  PESTICIDE: "violet",
  FERTILIZER: "earth",
  LOCATION: "brand",
};

function HighlightedText({ text, entities }) {
  const sorted = [...entities].sort((a, b) => a.start - b.start);
  const parts = [];
  let cursor = 0;

  sorted.forEach((entity, index) => {
    if (entity.start > cursor) {
      parts.push(<span key={`text-${cursor}`}>{text.slice(cursor, entity.start)}</span>);
    }
    parts.push(
      <span
        key={`entity-${entity.start}-${entity.label}-${index}`}
        title={`${entity.label} · ${entity.score}`}
        className={cn(
          "mx-0.5 inline rounded-md border px-1 py-0.5 font-medium",
          LABEL_STYLES[entity.label] ?? "border-line bg-surface-2 text-ink",
        )}
      >
        {text.slice(entity.start, entity.end)}
        <span className="ml-1 align-super text-[9px] font-bold uppercase opacity-70">{entity.label}</span>
      </span>,
    );
    cursor = Math.max(cursor, entity.end);
  });

  if (cursor < text.length) {
    parts.push(<span key={`text-${cursor}`}>{text.slice(cursor)}</span>);
  }

  return <p className="whitespace-pre-wrap text-[15px] leading-9 text-ink">{parts}</p>;
}

export default function NerStudio() {
  const { lang, t } = usePreferences();
  const c = COPY[lang];
  const [text, setText] = useState(INITIAL_TEXT);
  const [model, setModel] = useState("crf");
  const { data, loading, error, execute } = useRequest(nerPredict, {
    immediate: true,
    initialArgs: [{ text: INITIAL_TEXT, model: "crf" }],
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

  const avgScore = data?.entities.length
    ? data.entities.reduce((sum, entity) => sum + entity.score, 0) / data.entities.length
    : 0;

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

      <Card title={c.input} description={c.inputDesc} className="mb-5">
        <form onSubmit={submit} className="space-y-4">
          <Field label={c.text} htmlFor="ner-text">
            <Textarea
              id="ner-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              className="min-h-28"
              placeholder={INITIAL_TEXT}
            />
          </Field>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <Field label={c.model}>
              <SegmentedControl ariaLabel={c.model} value={model} onChange={setModel} options={MODELS} />
            </Field>
            <Button type="submit" icon={ScanText} disabled={loading || !text.trim()}>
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
              label={c.entityCount}
              value={formatNumber(data.entities.length, lang)}
              hint={c.entities}
              icon={Tags}
            />
            <StatTile
              label={c.tokens}
              value={formatNumber(data.tokens.length, lang)}
              hint={c.tokenTable}
              icon={Braces}
              tone="earth"
            />
            <StatTile
              label={c.modelLabel}
              value={data.model === "crf" ? "CRF" : "MuRIL"}
              hint={c.note}
              icon={Highlighter}
              tone="harvest"
            />
            <StatTile
              label={c.avgScore}
              value={formatDecimal(avgScore, 3, lang)}
              hint={c.score}
              icon={ScanText}
              tone="sky"
            />
          </div>

          <Card title={c.highlighted} description={c.highlightedDesc}>
            <div className="rounded-xl border border-line bg-surface-2/30 p-4">
              <HighlightedText text={data.text} entities={data.entities} />
            </div>
            <div className="mt-4">
              <p className="muted-label mb-2">{c.legend}</p>
              <div className="flex flex-wrap gap-2">
                {Object.keys(LABEL_STYLES).map((label) => (
                  <Badge key={label} tone={LABEL_TONES[label]}>
                    {label}
                  </Badge>
                ))}
              </div>
            </div>
          </Card>

          {data.entities.length ? (
            <Card title={c.entities} description={c.highlightedDesc}>
              <DataTable
                caption={c.entities}
                rows={data.entities.map((entity, index) => ({ ...entity, id: `${entity.start}-${index}` }))}
                columns={[
                  {
                    key: "text",
                    header: c.entity,
                    render: (row) => <span className="font-medium">{row.text}</span>,
                  },
                  {
                    key: "label",
                    header: c.label,
                    render: (row) => <Badge tone={LABEL_TONES[row.label]}>{row.label}</Badge>,
                  },
                  {
                    key: "span",
                    header: c.span,
                    render: (row) => (
                      <span className="font-mono text-xs text-muted">
                        {row.start}–{row.end}
                      </span>
                    ),
                  },
                  {
                    key: "score",
                    header: c.score,
                    align: "right",
                    render: (row) => formatDecimal(row.score, 3, lang),
                  },
                ]}
              />
            </Card>
          ) : (
            <Card>
              <EmptyState title={c.noEntities} description={c.noEntitiesDesc} icon={Tags} />
            </Card>
          )}

          <Card title={c.tokenTable} description={c.tokenTableDesc}>
            <div className="max-h-80 overflow-y-auto">
              <DataTable
                caption={c.tokenTable}
                rows={data.tokens.map((token, index) => ({
                  id: `${index}-${token}`,
                  token,
                  tag: data.tags[index] ?? "O",
                  index,
                }))}
                columns={[
                  { key: "index", header: "#", align: "right", className: "w-14" },
                  {
                    key: "token",
                    header: c.tokens,
                    render: (row) => <span className="font-medium">{row.token}</span>,
                  },
                  {
                    key: "tag",
                    header: c.label,
                    render: (row) => (
                      <span
                        className={cn(
                          "rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold",
                          row.tag === "O"
                            ? "bg-surface-2 text-muted"
                            : "bg-brand-100 text-brand-900 dark:bg-brand-950/60 dark:text-brand-200",
                        )}
                      >
                        {row.tag}
                      </span>
                    ),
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
