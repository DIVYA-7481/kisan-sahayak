import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, BookOpen, BrainCircuit, Gauge, RefreshCw, ScanLine, Sparkles, Wand2 } from "lucide-react";
import { lmGenerate, lmPerplexity, lmScore } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../lib/chartTheme.js";
import { cn } from "../lib/cn.js";
import { formatDecimal, formatNumber, formatPercent } from "../lib/format.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import StatTile from "../components/StatTile.jsx";
import ChartCard from "../components/ChartCard.jsx";
import DataTable from "../components/DataTable.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import EmptyState from "../components/EmptyState.jsx";
import { ExampleChips, Field, SegmentedControl, TextInput, Textarea } from "../components/controls.jsx";
import ChartTooltip from "../components/ChartTooltip.jsx";

const PAGE = getPage("lm");

const COPY = {
  hi: {
    title: "भाषा मॉडल",
    subtitle:
      "Unigram से 4-gram (Kneser-Ney) और LSTM भाषा मॉडल एक ही हिन्दी कृषि कॉर्पस पर प्रशिक्षित हैं। held-out perplexity की तुलना करें, अगला शब्द देखें और वाक्य स्कोर करें।",
    smallCorpus: "छोटा प्रशिक्षण कॉर्पस",
    split: "विभाजन",
    sentences: "वाक्य",
    bestModel: "सबसे कम test perplexity",
    vocab: "शब्दावली",
    vocabHint: (n) => `${n} प्रशिक्षण टोकन से`,
    oov: "Test OOV दर",
    oovHint: "ये टोकन <unk> बन जाते हैं, जिससे perplexity कम दिख सकती है",
    splitHint: "train / val / test",
    chartTitle: "Perplexity तुलना",
    chartDesc: "कम होना बेहतर है। train और test का बड़ा अंतर overfitting दिखाता है।",
    linear: "रैखिक",
    log: "लॉग",
    train: "Train",
    val: "Validation",
    test: "Test",
    tableTitle: "मॉडल तालिका",
    tableDesc: "सभी मॉडल एक ही शब्दावली और <unk> नियम साझा करते हैं, इसलिए perplexity सीधे तुलनीय है।",
    model: "मॉडल",
    smoothing: "Smoothing / संरचना",
    size: "आकार",
    ngrams: (n) => `${n} n-grams`,
    params: (n) => `${n} पैरामीटर`,
    predictor: "अगला शब्द",
    predictorDesc: "बीज पाठ लिखें; मॉडल अगले शब्द की शीर्ष 5 संभावनाएँ देगा। किसी विकल्प पर क्लिक करके उसे जोड़ें।",
    seed: "बीज पाठ",
    predict: "भविष्यवाणी करें",
    candidates: "शीर्ष 5 उम्मीदवार",
    context: "मॉडल का संदर्भ",
    emptyContext: "(वाक्य की शुरुआत)",
    continuation: "Greedy आगे का पाठ",
    scorer: "वाक्य स्कोरर",
    scorerDesc: "हर टोकन का log-probability हीटमैप। लाल = मॉडल अधिक चौंका (ऊँचा surprisal)।",
    sentence: "हिन्दी वाक्य",
    score: "स्कोर करें",
    perplexity: "Perplexity",
    totalLog: "कुल log-prob",
    oovCount: "OOV टोकन",
    low: "कम surprisal",
    high: "ऊँचा surprisal",
    oovLegend: "धराशायी किनारा = शब्दावली से बाहर (<unk>)",
    eos: "वाक्य समाप्त",
    number: "<संख्या>",
    lossTitle: "LSTM प्रशिक्षण loss",
    lossDesc: "प्रति टोकन cross-entropy (nats)। सर्वश्रेष्ठ validation epoch का मॉडल सहेजा गया है।",
    trainLoss: "Train loss",
    valLoss: "Validation loss",
    best: "सर्वश्रेष्ठ",
    noCurve: "कोई loss curve नहीं",
    noCurveDesc: "LSTM प्रशिक्षित नहीं है। PyTorch इंस्टॉल करके `python -m scripts.lm` चलाएँ।",
    examples: "उदाहरण",
    loading: "भाषा मॉडल लोड हो रहे हैं…",
    error: "भाषा मॉडल अनुरोध विफल",
    trainedAt: "प्रशिक्षित",
  },
  en: {
    title: "Language models",
    subtitle:
      "Unigram to 4-gram (Kneser-Ney) and LSTM language models trained on the same Hindi agricultural corpus. Compare held-out perplexity, predict the next word and score sentences.",
    smallCorpus: "Small training corpus",
    split: "Split",
    sentences: "sentences",
    bestModel: "Lowest test perplexity",
    vocab: "Vocabulary",
    vocabHint: (n) => `from ${n} training tokens`,
    oov: "Test OOV rate",
    oovHint: "These tokens become <unk>, which can make perplexity look lower",
    splitHint: "train / val / test",
    chartTitle: "Perplexity comparison",
    chartDesc: "Lower is better. A large gap between train and test signals overfitting.",
    linear: "Linear",
    log: "Log",
    train: "Train",
    val: "Validation",
    test: "Test",
    tableTitle: "Model table",
    tableDesc: "All models share one vocabulary and <unk> rule, so their perplexities are directly comparable.",
    model: "Model",
    smoothing: "Smoothing / architecture",
    size: "Size",
    ngrams: (n) => `${n} n-grams`,
    params: (n) => `${n} parameters`,
    predictor: "Next-word predictor",
    predictorDesc: "Type a seed; the model returns the top 5 next-word probabilities. Click a candidate to append it.",
    seed: "Seed text",
    predict: "Predict",
    candidates: "Top 5 candidates",
    context: "Model context",
    emptyContext: "(start of sentence)",
    continuation: "Greedy continuation",
    scorer: "Sentence scorer",
    scorerDesc: "Per-token log-probability heatmap. Red means the model was more surprised (higher surprisal).",
    sentence: "Hindi sentence",
    score: "Score",
    perplexity: "Perplexity",
    totalLog: "Total log-prob",
    oovCount: "OOV tokens",
    low: "Low surprisal",
    high: "High surprisal",
    oovLegend: "Dashed border = out of vocabulary (<unk>)",
    eos: "end of sentence",
    number: "<number>",
    lossTitle: "LSTM training loss",
    lossDesc: "Per-token cross-entropy (nats). The checkpoint from the best validation epoch is saved.",
    trainLoss: "Train loss",
    valLoss: "Validation loss",
    best: "Best",
    noCurve: "No loss curve",
    noCurveDesc: "The LSTM is not trained. Install PyTorch and run `python -m scripts.lm`.",
    examples: "Examples",
    loading: "Loading language models…",
    error: "Language model request failed",
    trainedAt: "Trained",
  },
};

const MODELS = [
  { value: "unigram", label: "Unigram" },
  { value: "bigram", label: "Bigram" },
  { value: "trigram", label: "Trigram" },
  { value: "fourgram", label: "4-gram" },
  { value: "lstm", label: "LSTM" },
];
const MODEL_LABEL = Object.fromEntries(MODELS.map((model) => [model.value, model.label]));

const SEED_EXAMPLES = ["गेहूं की फसल में", "धान की", "किसान भाई", "प्रति लीटर पानी में"];
const SENTENCE_EXAMPLES = [
  "गेहूं की फसल में पीला रतुआ रोग लगा है।",
  "किसान भाई समय पर फसल की जाँच करें।",
  "टमाटर के पत्तों पर काले धब्बे दिख रहे हैं।",
];

function displayToken(token, c) {
  if (token === "</s>") return `। (${c.eos})`;
  if (token === "<num>") return c.number;
  return token;
}

// Green (expected) to red (surprising); the scale is relative to the sentence's maximum surprisal.
function heatColor(fraction, dark) {
  const hue = Math.round(140 - 140 * Math.min(Math.max(fraction, 0), 1));
  return dark ? `hsl(${hue} 55% 26%)` : `hsl(${hue} 72% 84%)`;
}

function CorpusBanner({ corpus, c, lang }) {
  if (!corpus?.warning) return null;
  return (
    <div className="mb-5 flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/60 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
      <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
      <div className="min-w-0">
        <p className="font-semibold">{c.smallCorpus}</p>
        <p className="mt-0.5 text-xs leading-relaxed opacity-90">{corpus.warning}</p>
        <p className="mt-1 text-[11px] tabular-nums opacity-75">
          {c.split}: {formatNumber(corpus.train_sentences, lang)} / {formatNumber(corpus.val_sentences, lang)} /{" "}
          {formatNumber(corpus.test_sentences, lang)} {c.sentences} · {c.vocab}: {formatNumber(corpus.vocab_size, lang)} ·{" "}
          {c.oov}: {formatPercent(corpus.test_oov_rate, 1, lang)}
        </p>
      </div>
    </div>
  );
}

function NextWordPredictor({ c, lang }) {
  const [seed, setSeed] = useState(SEED_EXAMPLES[0]);
  const [model, setModel] = useState("trigram");
  const { data, loading, error, execute } = useRequest(lmGenerate, {
    immediate: true,
    initialArgs: [{ text: SEED_EXAMPLES[0], model: "trigram", top_k: 5, num_words: 6 }],
  });

  const run = (text = seed, chosen = model) => {
    if (!text.trim()) return;
    execute({ text, model: chosen, top_k: 5, num_words: 6 }).catch(() => {});
  };

  const appendCandidate = (token) => {
    const next = token === "</s>" ? `${seed.trim()}।` : `${seed.trim()} ${token === "<num>" ? "2" : token}`;
    setSeed(next);
    run(next);
  };

  const topProb = data?.candidates?.[0]?.prob || 1;

  return (
    <Card title={c.predictor} description={c.predictorDesc}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          run();
        }}
        className="space-y-3"
      >
        <Field label={c.seed} htmlFor="lm-seed">
          <TextInput id="lm-seed" value={seed} onChange={(event) => setSeed(event.target.value)} autoComplete="off" />
        </Field>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SegmentedControl
            ariaLabel={c.model}
            size="sm"
            value={model}
            onChange={(value) => {
              setModel(value);
              run(seed, value);
            }}
            options={MODELS}
          />
          <Button type="submit" size="sm" icon={Wand2} disabled={loading || !seed.trim()}>
            {c.predict}
          </Button>
        </div>
        <ExampleChips
          label={c.examples}
          items={SEED_EXAMPLES}
          onPick={(item) => {
            setSeed(item);
            run(item);
          }}
        />
      </form>

      {error && <ErrorBanner error={error} title={c.error} onRetry={() => run()} className="mt-4" />}

      {data && (
        <div className={cn("mt-5 space-y-4 transition-opacity", loading && "opacity-50")}>
          <p className="text-xs text-muted">
            {c.context}:{" "}
            <span className="font-mono text-ink">{data.context.length ? data.context.join(" ") : c.emptyContext}</span>
          </p>
          <div>
            <p className="muted-label mb-2">{c.candidates}</p>
            <ul className="space-y-1.5">
              {data.candidates.map((candidate, index) => (
                <li key={candidate.token}>
                  <button
                    type="button"
                    onClick={() => appendCandidate(candidate.token)}
                    className="group grid w-full grid-cols-[1.25rem_minmax(5rem,9rem)_1fr_3.5rem] items-center gap-2 rounded-lg px-1.5 py-1 text-left transition hover:bg-surface-2/70"
                  >
                    <span className="text-[11px] font-semibold tabular-nums text-muted">{index + 1}</span>
                    <span className="truncate text-sm font-medium text-ink">{displayToken(candidate.token, c)}</span>
                    <span className="h-2.5 overflow-hidden rounded-full bg-surface-2">
                      <span
                        className="block h-full rounded-full bg-brand-500 transition-all group-hover:bg-brand-600"
                        style={{ width: `${Math.max(3, (candidate.prob / topProb) * 100)}%` }}
                      />
                    </span>
                    <span className="text-right font-mono text-xs tabular-nums text-ink">
                      {formatPercent(candidate.prob, 1, lang)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          {data.continuation.length > 0 && (
            <div className="rounded-xl border border-line bg-surface-2/40 p-3">
              <p className="muted-label mb-1.5">{c.continuation}</p>
              <p className="text-sm leading-8 text-ink">
                <span className="text-muted">{data.seed} </span>
                {data.continuation.map((step, index) => (
                  <span
                    key={`${step.token}-${index}`}
                    title={formatPercent(step.prob, 1, lang)}
                    className="mx-0.5 rounded-md bg-brand-100 px-1.5 py-0.5 font-medium text-brand-900 dark:bg-brand-950/60 dark:text-brand-100"
                  >
                    {step.token === "</s>" ? "।" : displayToken(step.token, c)}
                  </span>
                ))}
              </p>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}

function SentenceScorer({ c, lang, dark }) {
  const [text, setText] = useState(SENTENCE_EXAMPLES[0]);
  const [model, setModel] = useState("trigram");
  const { data, loading, error, execute } = useRequest(lmScore, {
    immediate: true,
    initialArgs: [{ text: SENTENCE_EXAMPLES[0], model: "trigram" }],
  });

  const run = (value = text, chosen = model) => {
    if (!value.trim()) return;
    execute({ text: value, model: chosen }).catch(() => {});
  };

  const maxSurprisal = data ? Math.max(1, ...data.tokens.map((token) => -token.log_prob)) : 1;

  return (
    <Card title={c.scorer} description={c.scorerDesc}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          run();
        }}
        className="space-y-3"
      >
        <Field label={c.sentence} htmlFor="lm-sentence">
          <Textarea id="lm-sentence" value={text} onChange={(event) => setText(event.target.value)} className="min-h-20" />
        </Field>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SegmentedControl
            ariaLabel={c.model}
            size="sm"
            value={model}
            onChange={(value) => {
              setModel(value);
              run(text, value);
            }}
            options={MODELS}
          />
          <Button type="submit" size="sm" icon={ScanLine} disabled={loading || !text.trim()}>
            {c.score}
          </Button>
        </div>
        <ExampleChips
          label={c.examples}
          items={SENTENCE_EXAMPLES}
          onPick={(item) => {
            setText(item);
            run(item);
          }}
        />
      </form>

      {error && <ErrorBanner error={error} title={c.error} onRetry={() => run()} className="mt-4" />}

      {data && (
        <div className={cn("mt-5 space-y-4 transition-opacity", loading && "opacity-50")}>
          <div className="grid grid-cols-3 gap-2">
            {[
              [c.perplexity, formatDecimal(data.perplexity, 2, lang)],
              [c.totalLog, formatDecimal(data.total_log_prob, 2, lang)],
              [c.oovCount, `${formatNumber(data.num_oov, lang)} / ${formatNumber(data.num_tokens, lang)}`],
            ].map(([label, value]) => (
              <div key={label} className="rounded-xl border border-line bg-surface-2/40 px-3 py-2">
                <p className="muted-label">{label}</p>
                <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-ink">{value}</p>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-line bg-surface-2/30 p-3">
            <p className="flex flex-wrap gap-1.5 text-[15px] leading-relaxed">
              {data.tokens.map((token, index) => {
                const surprisal = -token.log_prob;
                return (
                  <span
                    key={`${token.token}-${index}`}
                    title={`log p = ${formatDecimal(token.log_prob, 3, lang)} · p = ${formatPercent(Math.exp(token.log_prob), 2, lang)} · ${formatDecimal(surprisal, 2, lang)} nats`}
                    style={{ backgroundColor: heatColor(surprisal / maxSurprisal, dark) }}
                    className={cn(
                      "inline-flex flex-col items-center rounded-md px-1.5 pb-0.5 pt-1 text-ink",
                      token.oov ? "border border-dashed border-ink/50" : "border border-transparent",
                      token.boundary && "font-mono text-xs",
                    )}
                  >
                    <span className="font-medium">{token.boundary ? "</s>" : token.token}</span>
                    <span className="font-mono text-[10px] tabular-nums opacity-70">
                      {formatDecimal(token.log_prob, 2, lang)}
                    </span>
                  </span>
                );
              })}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted">
            <span>{c.low}</span>
            <span
              className="h-2 w-32 rounded-full"
              style={{
                background: `linear-gradient(to right, ${[0, 0.25, 0.5, 0.75, 1].map((f) => heatColor(f, dark)).join(", ")})`,
              }}
            />
            <span>
              {c.high} ({formatDecimal(maxSurprisal, 1, lang)} nats)
            </span>
            <span className="ml-auto">{c.oovLegend}</span>
          </div>
        </div>
      )}
    </Card>
  );
}

export default function LanguageModels() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [scale, setScale] = useState("linear");
  const { data, loading, error, execute } = useRequest(lmPerplexity, { immediate: true, initialArgs: [{}] });

  const refresh = () => execute({}).catch(() => {});
  const evaluation = data?.evaluation ?? [];
  const corpus = data?.corpus;
  const best = evaluation.length
    ? evaluation.reduce((low, row) => (row.test_perplexity < low.test_perplexity ? row : low))
    : null;
  const chartData = evaluation.map((row) => ({
    name: MODEL_LABEL[row.model] ?? row.model,
    train: row.train_perplexity,
    val: row.val_perplexity,
    test: row.test_perplexity,
  }));

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={data ? data.mock : true}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={refresh} disabled={loading}>
            {t("common.refresh")}
          </Button>
        }
      />

      <CorpusBanner corpus={corpus} c={c} lang={lang} />
      {error && <ErrorBanner error={error} title={c.error} onRetry={refresh} className="mb-5" />}

      {loading && !data ? (
        <Loader label={c.loading} />
      ) : data ? (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              label={c.bestModel}
              value={best ? MODEL_LABEL[best.model] : "—"}
              hint={best ? `${formatDecimal(best.test_perplexity, 2, lang)} · ${best.smoothing}` : null}
              icon={BrainCircuit}
            />
            <StatTile
              label={c.split}
              value={
                corpus
                  ? `${formatNumber(corpus.train_sentences, lang)}/${formatNumber(corpus.val_sentences, lang)}/${formatNumber(corpus.test_sentences, lang)}`
                  : "—"
              }
              hint={c.splitHint}
              icon={BookOpen}
              tone="earth"
            />
            <StatTile
              label={c.vocab}
              value={formatNumber(corpus?.vocab_size, lang)}
              hint={corpus ? c.vocabHint(formatNumber(corpus.train_tokens, lang)) : null}
              icon={Sparkles}
              tone="sky"
            />
            <StatTile
              label={c.oov}
              value={formatPercent(corpus?.test_oov_rate, 1, lang)}
              hint={c.oovHint}
              icon={Gauge}
              tone="harvest"
            />
          </div>

          <div className="grid gap-5 xl:grid-cols-[1.2fr_1fr]">
            <ChartCard
              title={c.chartTitle}
              description={c.chartDesc}
              height={300}
              action={
                <SegmentedControl
                  ariaLabel="scale"
                  size="sm"
                  value={scale}
                  onChange={setScale}
                  options={[
                    { value: "linear", label: c.linear },
                    { value: "log", label: c.log },
                  ]}
                />
              }
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                  <CartesianGrid vertical={false} stroke={colors.grid} />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11 }}
                    stroke={colors.axis}
                    height={X_TITLE_HEIGHT}
                    label={xTitle(pick(lang, "भाषा मॉडल", "Language model"), colors)}
                  />
                  <YAxis
                    scale={scale}
                    domain={scale === "log" ? [1, "auto"] : [0, "auto"]}
                    allowDataOverflow
                    tick={{ fontSize: 11 }}
                    stroke={colors.axis}
                    width={64}
                    label={yTitle(
                      scale === "log"
                        ? pick(lang, "Perplexity (लॉग स्केल, कम बेहतर)", "Perplexity (log scale, lower is better)")
                        : pick(lang, "Perplexity (कम बेहतर)", "Perplexity (lower is better)"),
                      colors,
                    )}
                  />
                  <Tooltip
                    content={<ChartTooltip valueFormatter={(value) => formatDecimal(value, 2, lang)} />}
                    cursor={{ fill: colors.cursor }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar isAnimationActive={false} dataKey="train" name={c.train} fill={colors.palette[1]} radius={[4, 4, 0, 0]} />
                  <Bar isAnimationActive={false} dataKey="val" name={c.val} fill={colors.palette[3]} radius={[4, 4, 0, 0]} />
                  <Bar isAnimationActive={false} dataKey="test" name={c.test} fill={colors.palette[0]} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title={c.lossTitle}
              description={c.lossDesc}
              height={300}
              action={data.best_epoch ? <Badge tone="brand">{c.best}: epoch {data.best_epoch}</Badge> : null}
            >
              {data.loss_curve.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.loss_curve} margin={{ top: 8, right: 16, bottom: 4, left: 8 }}>
                    <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" />
                    <XAxis
                      dataKey="epoch"
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "प्रशिक्षण epoch", "Training epoch"), colors)}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      domain={["auto", "auto"]}
                      width={64}
                      label={yTitle(pick(lang, "Cross-entropy loss (nats/टोकन)", "Cross-entropy loss (nats/token)"), colors)}
                    />
                    <Tooltip
                      content={
                        <ChartTooltip
                          labelFormatter={(epoch) => `epoch ${epoch}`}
                          valueFormatter={(value) => formatDecimal(value, 3, lang)}
                        />
                      }
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    {data.best_epoch && (
                      <ReferenceLine x={data.best_epoch} stroke={colors.palette[1]} strokeDasharray="4 4" />
                    )}
                    <Line isAnimationActive={false} type="monotone" dataKey="train_loss" name={c.trainLoss} stroke={colors.palette[2]} strokeWidth={2} dot={false} />
                    <Line isAnimationActive={false} type="monotone" dataKey="val_loss" name={c.valLoss} stroke={colors.palette[0]} strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="grid h-full place-items-center">
                  <EmptyState title={c.noCurve} description={c.noCurveDesc} icon={BrainCircuit} />
                </div>
              )}
            </ChartCard>
          </div>

          <Card title={c.tableTitle} description={c.tableDesc}>
            <DataTable
              caption={c.tableTitle}
              rows={evaluation.map((row) => ({ ...row, id: row.model }))}
              columns={[
                {
                  key: "model",
                  header: c.model,
                  render: (row) => (
                    <span className="inline-flex items-center gap-2 font-semibold">
                      {MODEL_LABEL[row.model]}
                      {best?.model === row.model && <Badge tone="brand">{c.best}</Badge>}
                    </span>
                  ),
                },
                { key: "smoothing", header: c.smoothing, render: (row) => <span className="text-xs text-muted">{row.smoothing}</span> },
                { key: "train", header: c.train, align: "right", render: (row) => formatDecimal(row.train_perplexity, 2, lang) },
                { key: "val", header: c.val, align: "right", render: (row) => formatDecimal(row.val_perplexity, 2, lang) },
                {
                  key: "test",
                  header: c.test,
                  align: "right",
                  render: (row) => <span className="font-semibold">{formatDecimal(row.test_perplexity, 2, lang)}</span>,
                },
                {
                  key: "size",
                  header: c.size,
                  align: "right",
                  render: (row) => (
                    <span className="text-xs text-muted">
                      {row.num_params ? c.params(formatNumber(row.num_params, lang)) : c.ngrams(formatNumber(row.num_ngrams, lang))}
                    </span>
                  ),
                },
              ]}
              dense
            />
            {corpus?.trained_at && (
              <p className="mt-2 text-[11px] text-muted">
                {c.trainedAt}: {new Date(corpus.trained_at).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN")}
              </p>
            )}
          </Card>
        </div>
      ) : null}

      <div className="mt-5 grid gap-5 xl:grid-cols-2">
        <NextWordPredictor c={c} lang={lang} />
        <SentenceScorer c={c} lang={lang} dark={theme === "dark"} />
      </div>
    </>
  );
}
