import { useState } from "react";
import { AlertTriangle, GitCompare, ScanText } from "lucide-react";
import { nerCompare } from "../../api/client";
import { useRequest } from "../../hooks/useRequest.js";
import { cn } from "../../lib/cn.js";
import { formatDecimal, formatPercent } from "../../lib/format.js";
import Card from "../../components/Card.jsx";
import Button from "../../components/Button.jsx";
import Badge from "../../components/Badge.jsx";
import DataTable from "../../components/DataTable.jsx";
import ErrorBanner from "../../components/ErrorBanner.jsx";
import Loader from "../../components/Loader.jsx";
import { ExampleChips, Field, SegmentedControl, Textarea } from "../../components/controls.jsx";
import HighlightedText from "./HighlightedText.jsx";
import { ENTITY_LABELS, LABEL_DOT, labelName } from "./labels.js";

const COPY = {
  hi: {
    input: "NER आज़माएँ",
    inputDesc: "वाक्य लिखें; दोनों मॉडल एक साथ चलेंगे।",
    text: "हिन्दी वाक्य",
    run: "इकाइयाँ पहचानें",
    examples: "उदाहरण",
    show: "हाइलाइट मॉडल",
    highlighted: "हाइलाइट किया गया पाठ",
    sideBySide: "CRF बनाम Transformer",
    sideBySideDesc: "दोनों मॉडलों की इकाइयाँ और टोकन-स्तर पर असहमति।",
    agreement: "टोकन सहमति",
    unavailable: "मॉडल उपलब्ध नहीं",
    noEntities: "कोई इकाई नहीं मिली",
    tokenDiff: "टोकन टैग तुलना",
    tokenDiffDesc: "पीली पंक्तियाँ वे टोकन हैं जहाँ दोनों मॉडल अलग टैग देते हैं।",
    token: "टोकन",
    loading: "इकाइयाँ पहचानी जा रही हैं…",
    error: "NER अनुरोध विफल",
    legend: "लेबल",
    mock: "नमूना मॉडल (mock)",
  },
  en: {
    input: "Try NER",
    inputDesc: "Enter a sentence; both models run together.",
    text: "Hindi sentence",
    run: "Detect entities",
    examples: "Examples",
    show: "Highlight model",
    highlighted: "Highlighted text",
    sideBySide: "CRF vs transformer",
    sideBySideDesc: "Entities from both models and where they disagree at token level.",
    agreement: "Token agreement",
    unavailable: "Model unavailable",
    noEntities: "No entities found",
    tokenDiff: "Token tag comparison",
    tokenDiffDesc: "Amber rows are tokens where the two models assign different tags.",
    token: "Token",
    loading: "Detecting entities…",
    error: "NER request failed",
    legend: "Labels",
    mock: "Sample model (mock)",
  },
};

const EXAMPLES = [
  "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है, प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
  "टमाटर में पछेती झुलसा रोग के कारण पत्तियाँ सूख रही हैं; मैंकोज़ेब 2.5 ग्राम प्रति लीटर का छिड़काव करें।",
  "धान की फसल में तना छेदक लगा है, करनाल के किसान यूरिया की मात्रा कम करें।",
];

const MODEL_LABEL = { crf: "CRF", transformer: "Transformer" };

function ModelColumn({ output, text, c, lang }) {
  return (
    <div className="rounded-xl border border-line p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold text-ink">{MODEL_LABEL[output.model]}</p>
        {output.model_name && <span className="truncate text-[11px] text-muted">{output.model_name}</span>}
      </div>
      {output.available ? (
        <>
          <HighlightedText text={text} entities={output.entities} lang={lang} className="text-sm leading-8" />
          <div className="mt-3 flex flex-wrap gap-1.5">
            {output.entities.length ? (
              output.entities.map((entity) => (
                <span key={`${entity.start}-${entity.label}`} className="inline-flex items-center gap-1 rounded-md bg-surface-2 px-1.5 py-0.5 text-[11px]">
                  <span className={cn("h-1.5 w-1.5 rounded-full", LABEL_DOT[entity.label])} />
                  {entity.text}
                  <span className="text-muted">{formatDecimal(entity.score, 2, lang)}</span>
                </span>
              ))
            ) : (
              <span className="text-xs text-muted">{c.noEntities}</span>
            )}
          </div>
        </>
      ) : (
        <p className="flex items-start gap-2 rounded-lg bg-harvest-50/70 px-3 py-2 text-xs text-harvest-900 dark:bg-harvest-950/30 dark:text-harvest-100">
          <AlertTriangle size={14} className="mt-0.5 shrink-0" />
          <span>
            <span className="font-semibold">{c.unavailable}.</span> {output.error}
          </span>
        </p>
      )}
    </div>
  );
}

export default function TryNer({ lang }) {
  const c = COPY[lang];
  const [text, setText] = useState(EXAMPLES[0]);
  const [shown, setShown] = useState("crf");
  const { data, loading, error, execute } = useRequest(nerCompare, { immediate: true, initialArgs: [{ text: EXAMPLES[0] }] });

  const run = (value = text) => {
    if (!value.trim()) return;
    execute({ text: value }).catch(() => {});
  };

  const outputs = data?.outputs ?? [];
  const active = outputs.find((output) => output.model === shown && output.available) ?? outputs.find((output) => output.available);
  const [crf, transformer] = [outputs.find((o) => o.model === "crf"), outputs.find((o) => o.model === "transformer")];
  const bothAvailable = crf?.available && transformer?.available;

  return (
    <div className="space-y-5">
      <Card title={c.input} description={c.inputDesc}>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            run();
          }}
          className="space-y-4"
        >
          <Field label={c.text} htmlFor="ner-try-text">
            <Textarea id="ner-try-text" value={text} onChange={(event) => setText(event.target.value)} className="min-h-24" />
          </Field>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <Field label={c.show}>
              <SegmentedControl
                ariaLabel={c.show}
                value={shown}
                onChange={setShown}
                options={[
                  { value: "crf", label: "CRF" },
                  { value: "transformer", label: "Transformer" },
                ]}
              />
            </Field>
            <Button type="submit" icon={ScanText} disabled={loading || !text.trim()}>
              {c.run}
            </Button>
          </div>
          <ExampleChips
            label={c.examples}
            items={EXAMPLES}
            onPick={(item) => {
              setText(item);
              run(item);
            }}
          />
        </form>
      </Card>

      {error && <ErrorBanner error={error} title={c.error} onRetry={() => run()} />}
      {loading && !data && <Loader label={c.loading} />}

      {data && (
        <div className={cn("space-y-5 transition-opacity", loading && "opacity-50")}>
          {active && (
            <Card
              title={`${c.highlighted} · ${MODEL_LABEL[active.model]}`}
              description={active.model_name}
              actions={
                <>
                  {data.mock && <Badge tone="harvest">{c.mock}</Badge>}
                  {active.model !== shown && <Badge tone="harvest">{c.unavailable}: {MODEL_LABEL[shown]}</Badge>}
                </>
              }
            >
              <div className="rounded-xl border border-line bg-surface-2/30 p-4">
                <HighlightedText text={data.text} entities={active.entities} lang={lang} />
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="muted-label">{c.legend}</span>
                {ENTITY_LABELS.map((label) => (
                  <span key={label.value} className="inline-flex items-center gap-1 text-[11px] text-muted">
                    <span className={cn("h-2 w-2 rounded-full", LABEL_DOT[label.value])} />
                    {labelName(label.value, lang)}
                  </span>
                ))}
              </div>
            </Card>
          )}

          <Card
            title={c.sideBySide}
            description={c.sideBySideDesc}
            actions={
              data.agreement != null ? (
                <Badge tone="brand">
                  <GitCompare size={11} />
                  {c.agreement}: {formatPercent(data.agreement, 0, lang)}
                </Badge>
              ) : null
            }
          >
            <div className="grid gap-4 lg:grid-cols-2">
              {outputs.map((output) => (
                <ModelColumn key={output.model} output={output} text={data.text} c={c} lang={lang} />
              ))}
            </div>
          </Card>

          {bothAvailable && (
            <Card title={c.tokenDiff} description={c.tokenDiffDesc}>
              <div className="max-h-80 overflow-y-auto">
                <DataTable
                  caption={c.tokenDiff}
                  rows={data.tokens.map((token, i) => ({
                    id: `${i}-${token}`,
                    index: i,
                    token,
                    crf: crf.tags[i] ?? "O",
                    transformer: transformer.tags[i] ?? "O",
                  }))}
                  columns={[
                    { key: "index", header: "#", align: "right", className: "w-12" },
                    { key: "token", header: c.token, render: (row) => <span className="font-medium">{row.token}</span> },
                    ...["crf", "transformer"].map((key) => ({
                      key,
                      header: MODEL_LABEL[key],
                      render: (row) => (
                        <span
                          className={cn(
                            "rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold",
                            row.crf !== row.transformer
                              ? "bg-harvest-100 text-harvest-900 dark:bg-harvest-950/60 dark:text-harvest-100"
                              : row[key] === "O"
                                ? "bg-surface-2 text-muted"
                                : "bg-brand-100 text-brand-900 dark:bg-brand-950/60 dark:text-brand-200",
                          )}
                        >
                          {row[key]}
                        </span>
                      ),
                    })),
                  ]}
                  dense
                />
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
