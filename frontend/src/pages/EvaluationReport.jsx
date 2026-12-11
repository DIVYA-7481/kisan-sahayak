import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  CircleDashed,
  Database,
  Download,
  Gauge,
  Info,
  Layers,
  Printer,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  Tags,
  Target,
  Trophy,
} from "lucide-react";
import { evaluationSummary } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../lib/chartTheme.js";
import { cn } from "../lib/cn.js";
import { formatDate, formatDecimal, formatNumber, formatPercent } from "../lib/format.js";
import { downloadEvaluationMarkdown } from "../lib/evaluationMarkdown.js";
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
import ConfusionHeatmap from "../components/ConfusionHeatmap.jsx";
import EmptyState from "../components/EmptyState.jsx";
import { INTENT_LABELS, STYLE_LABELS } from "./intent/labels.js";

const PAGE = getPage("evaluation");

const COPY = {
  hi: {
    title: "मूल्यांकन रिपोर्ट",
    subtitle: "छह मॉड्यूलों के सेव किए गए artifacts से एक साझा रिपोर्ट: कॉर्पस, एम्बेडिंग, भाषा मॉडल, NER, इरादा और रिट्रीवल — चार्ट, अपने-आप लिखे निष्कर्ष, सीमाएँ और PDF/Markdown निर्यात।",
    exportMd: "Markdown निर्यात",
    exportPdf: "PDF निर्यात",
    exportFailed: "Markdown फ़ाइल नहीं बन सकी",
    mockTitle: "नमूना मूल्यांकन",
    mockBody: "इस पेज की संख्याएँ UI जाँच के लिए mock हैं, किसी प्रशिक्षित मॉडल का माप नहीं। किसी भी आंकड़े को रिपोर्ट में लेने से पहले evaluation और संबंधित मॉड्यूल को real mode में चलाएँ।",
    partialTitle: "आंशिक रिपोर्ट",
    partialBody: (missing) => `${missing} मॉड्यूल के artifacts अभी नहीं बने। अनुपलब्ध सेक्शन नीचे rebuild command के साथ दिखते हैं; बाकी रिपोर्ट काम करती है।`,
    summary: "कार्यकारी सारांश",
    summaryDesc: "हर मॉड्यूल की अपनी मेट्रिक्स फ़ाइल से बना सारांश; नया प्रशिक्षण या rescoring नहीं।",
    coverage: "रिपोर्ट कवरेज",
    coverageDesc: "कौन-सा मॉड्यूल मापा गया, कहाँ से आया और कब बना। एक missing artifact पूरे पेज को नहीं रोकता।",
    available: "मापे गए",
    generated: "तैयार",
    source: "स्रोत",
    datasets: "मूल्यांकन सेट",
    heroCorpus: "कॉर्पस टोकन",
    heroEmbedding: "एम्बेडिंग sanity",
    heroIntent: "इरादा सटीकता",
    heroNer: "NER इकाई F1",
    heroRetrieval: "रिट्रीवल MRR",
    heroLm: "सर्वोत्तम test ppl",
    docs: "दस्तावेज़",
    sentences: "वाक्य",
    tokens: "टोकन",
    vocab: "शब्दावली",
    hapax: "एक-बार शब्द",
    ttr: "टाइप-टोकन अनुपात",
    avgSentence: "औसत वाक्य लंबाई",
    codeMixed: "कोड-मिक्स / अंग्रेज़ी",
    numeric: "अंकीय टोकन",
    topTerms: "सबसे आम शब्द",
    topTermsDesc: "कॉर्पस के शीर्ष 10 टोकन; पूरी सूची मॉड्यूल 1 में है।",
    categoryMix: "श्रेणी विभाजन",
    notMeasured: "यह मॉड्यूल अभी मापा नहीं गया",
    unavailable: "अनुपलब्ध",
    rebuild: "इस सेक्शन को बनाने के लिए:",
    findings: "मुख्य निष्कर्ष",
    findingsDesc: "artifacts से अपने-आप लिखे गए निष्कर्ष; ये हर मॉड्यूल पेज के आंकड़ों से मेल खाते हैं।",
    moduleDetails: "मॉड्यूल विवरण",
    moduleDetailsDesc: "हर मॉड्यूल का मुख्य परिणाम, उसका चार्ट और वही तालिका जो रिपोर्ट में जाएगी।",
    corpusTitle: "कॉर्पस",
    corpusDesc: "सभी डाउनस्ट्रीम स्कोर की सबसे बड़ी सीमा: डेटा का आकार और विविधता।",
    embTitle: "एम्बेडिंग sanity",
    embDesc: "सेव किए गए FastText और Word2Vec वेक्टर पर neighbour जाँच; यह प्रशिक्षण का प्रमाण है, downstream accuracy नहीं।",
    model: "मॉडल",
    dim: "आयाम",
    checks: "sanity जाँच",
    checksDesc: "हर जाँच का परिणाम और उसका कारण।",
    probeChart: "प्रोब hit-rate",
    probeChartDesc: "हर प्रोब शब्द के top-5 neighbours में same-category हिस्सा (चार श्रेणियों पर यादृच्छिक ≈25%)।",
    probeDetails: "neighbour प्रोब विवरण",
    word: "शब्द",
    category: "श्रेणी",
    hitRate: "हिट दर",
    neighbours: "शीर्ष neighbours",
    randomBaseline: "यादृच्छिक ≈25%",
    lmTitle: "भाषा मॉडल",
    lmDesc: "एक ही शब्दावली पर n-gram और LSTM की held-out perplexity; कम बेहतर।",
    trainPpl: "Train ppl",
    valPpl: "Val ppl",
    testPpl: "Test ppl",
    split: "वाक्य विभाजन",
    train: "Train",
    val: "Val",
    test: "Test",
    kind: "प्रकार",
    oov: "Test OOV",
    bestModel: "सर्वोत्तम मॉडल",
    lowerBetter: "कम बेहतर",
    size: "आकार",
    nerTitle: "NER",
    nerDesc: "Exact-match इकाई-स्तरीय स्कोर: सीमा और लेबल दोनों सही होने चाहिए।",
    precision: "Precision",
    recall: "Recall",
    f1: "F1",
    macroF1: "Macro-F1",
    tokenAcc: "टोकन सटीकता",
    testEntities: "test इकाइयाँ",
    silverNote: "Silver लेबल: CRF gazetteer को feature के रूप में भी देखता है, इसलिए स्कोर circular है।",
    intentTitle: "इरादा वर्गीकरण",
    intentDesc: "पाँच-वर्गीय वर्गीकरण की test सटीकता, प्रति-वर्ग प्रदर्शन और confusion matrix।",
    accuracy: "सटीकता",
    cv: "CV सटीकता",
    testQueries: "test प्रश्न",
    perClass: "प्रति इरादा प्रदर्शन",
    support: "Support",
    confusion: "Confusion matrix",
    confusionDesc: "पंक्ति = सही इरादा, स्तंभ = अनुमानित; रंग पंक्ति के अनुपात से।",
    trueLabel: "सही लेबल ↓",
    retTitle: "रिट्रीवल",
    retDesc: "एक ही मूल्यांकन सेट पर TF-IDF, एम्बेडिंग और reranker की गुणवत्ता और लेटेंसी।",
    recall1: "Recall@1",
    recall3: "Recall@3",
    recall5: "Recall@5",
    mrr: "MRR",
    latency: "लेटेंसी p50 / p95",
    kbEntries: "KB प्रविष्टियाँ",
    evalQuestions: "मूल्यांकन प्रश्न",
    bestMrr: "सर्वोत्तम MRR",
    method: "विधि",
    type: "प्रकार",
    byType: "प्रश्न-प्रकार के अनुसार",
    byTypeDesc: "सर्वोत्तम विधि का प्रकार-वार प्रदर्शन; छोटे n पर एक-दो प्रश्न पूरा स्कोर बदल देते हैं।",
    methodErrors: "विधि त्रुटियाँ",
    p50: "p50",
    p95: "p95",
    errors: "विफलता उदाहरण",
    errorsDesc: "वे उदाहरण जिन्हें अगले iteration में देखना चाहिए; ये intent और retrieval artifacts से आते हैं।",
    noErrors: "इस रिपोर्ट में कोई त्रुटि उदाहरण नहीं है।",
    expected: "अपेक्षित",
    predicted: "अनुमानित",
    input: "इनपुट",
    task: "कार्य",
    limits: "सीमाएँ और नैतिकता",
    limitsDesc: "ये संख्याएँ उत्पादन-स्तरीय सटीकता नहीं हैं; रिपोर्ट के साथ ये सीमाएँ भी पढ़ें।",
    severity: "गंभीरता",
    exportNote: "Markdown पूरी रिपोर्ट को दोबारा बनाता है; PDF ब्राउज़र के Print → Save as PDF से बनता है और ऐप का chrome छिपा रहता है।",
    sample: "नमूना",
    measured: "मापा गया",
    status: { ok: "मापा गया", partial: "आंशिक", missing: "अनुपलब्ध", error: "त्रुटि" },
    tones: { positive: "सकारात्मक", neutral: "तटस्थ", warning: "चेतावनी", critical: "गंभीर" },
    severities: { high: "उच्च", medium: "मध्यम", low: "कम" },
    categories: {
      wrong_advice: "गलत सलाह",
      data_bias: "डेटा पूर्वाग्रह",
      small_data: "छोटा डेटा",
      measurement: "मापन",
      coverage: "कवरेज",
      privacy: "निजता",
    },
    checkStatus: { pass: "पास", warn: "चेतावनी", fail: "विफल", skip: "छोड़ा" },
    methods: { tfidf: "TF-IDF", embedding: "एम्बेडिंग + FAISS", transformer: "एम्बेडिंग + reranker" },
    errorsLoad: "मूल्यांकन रिपोर्ट नहीं मिली",
    loading: "मूल्यांकन रिपोर्ट लोड हो रही है…",
  },
  en: {
    title: "Evaluation report",
    subtitle: "One report from the saved artifacts of all six modules: corpus, embeddings, language models, NER, intent and retrieval — with charts, auto-written findings, limitations and PDF/Markdown export.",
    exportMd: "Export Markdown",
    exportPdf: "Export PDF",
    exportFailed: "Could not build the Markdown file",
    mockTitle: "Sample evaluation",
    mockBody: "The numbers on this page are mock values for UI review, not measurements of a trained model. Switch evaluation and the module you want to quote to real mode before using any number.",
    partialTitle: "Partial report",
    partialBody: (missing) => `${missing} module artifact(s) have not been built yet. Missing sections show a rebuild command below; the rest of the report still works.`,
    summary: "Executive summary",
    summaryDesc: "Built from each module's own metrics file; nothing is retrained or rescored.",
    coverage: "Report coverage",
    coverageDesc: "Which module was measured, where its artifact lives and when it was built. A missing artifact never blocks the whole page.",
    available: "Measured",
    generated: "Generated",
    source: "Source",
    datasets: "Evaluation sets",
    heroCorpus: "Corpus tokens",
    heroEmbedding: "Embedding sanity",
    heroIntent: "Intent accuracy",
    heroNer: "NER entity F1",
    heroRetrieval: "Retrieval MRR",
    heroLm: "Best test ppl",
    docs: "Documents",
    sentences: "Sentences",
    tokens: "Tokens",
    vocab: "Vocabulary",
    hapax: "Hapax terms",
    ttr: "Type-token ratio",
    avgSentence: "Average sentence length",
    codeMixed: "Code-mixed / English",
    numeric: "Numeric tokens",
    topTerms: "Most frequent terms",
    topTermsDesc: "The corpus's top 10 tokens; the full distribution is on Module 1.",
    categoryMix: "Category mix",
    notMeasured: "This module has not been measured yet",
    unavailable: "Unavailable",
    rebuild: "To build this section:",
    findings: "Key findings",
    findingsDesc: "Written automatically from the artifacts; each statement matches the numbers on that module's page.",
    moduleDetails: "Module details",
    moduleDetailsDesc: "Each module's headline result, its chart and the table that belongs in the report.",
    corpusTitle: "Corpus",
    corpusDesc: "The main ceiling on every downstream score: data size and diversity.",
    embTitle: "Embedding sanity",
    embDesc: "Neighbour checks on the saved FastText and Word2Vec vectors; evidence that training worked, not downstream accuracy.",
    model: "Model",
    dim: "Dimensions",
    checks: "Sanity checks",
    checksDesc: "Each check's result and the reason behind it.",
    probeChart: "Probe hit-rate",
    probeChartDesc: "The same-category share of each probe word's top-5 neighbours (random across four categories ≈25%).",
    probeDetails: "Neighbour probe details",
    word: "Word",
    category: "Category",
    hitRate: "Hit rate",
    neighbours: "Top neighbours",
    randomBaseline: "Random ≈25%",
    lmTitle: "Language models",
    lmDesc: "Held-out perplexity for the n-gram and LSTM models on the same vocabulary; lower is better.",
    trainPpl: "Train ppl",
    valPpl: "Val ppl",
    testPpl: "Test ppl",
    split: "Sentence split",
    train: "Train",
    val: "Val",
    test: "Test",
    kind: "Kind",
    oov: "Test OOV",
    bestModel: "Best model",
    lowerBetter: "Lower is better",
    size: "Size",
    nerTitle: "NER",
    nerDesc: "Exact-match entity-level scores: both the boundary and the label must be right.",
    precision: "Precision",
    recall: "Recall",
    f1: "F1",
    macroF1: "Macro-F1",
    tokenAcc: "Token accuracy",
    testEntities: "test entities",
    silverNote: "Silver labels: the CRF also sees the gazetteer as a feature, so this score is circular.",
    intentTitle: "Intent classification",
    intentDesc: "Test accuracy, per-class performance and the confusion matrix of the five-class classifier.",
    accuracy: "Accuracy",
    cv: "CV accuracy",
    testQueries: "test queries",
    perClass: "Performance per intent",
    support: "Support",
    confusion: "Confusion matrix",
    confusionDesc: "Rows are the true intent, columns the prediction; shading is the share of the row.",
    trueLabel: "True label ↓",
    retTitle: "Retrieval",
    retDesc: "Quality and latency of TF-IDF, embedding search and the reranker on the same evaluation set.",
    recall1: "Recall@1",
    recall3: "Recall@3",
    recall5: "Recall@5",
    mrr: "MRR",
    latency: "Latency p50 / p95",
    kbEntries: "KB entries",
    evalQuestions: "Evaluation questions",
    bestMrr: "Best MRR",
    method: "Method",
    type: "Type",
    byType: "By question type",
    byTypeDesc: "The best method's per-type performance; with small n, one or two questions move the whole score.",
    methodErrors: "Method errors",
    p50: "p50",
    p95: "p95",
    errors: "Failure examples",
    errorsDesc: "Examples worth revisiting in the next iteration, drawn from the intent and retrieval artifacts.",
    noErrors: "This report has no error examples.",
    expected: "Expected",
    predicted: "Predicted",
    input: "Input",
    task: "Task",
    limits: "Limitations and ethics",
    limitsDesc: "These numbers are not production accuracy; read these limitations alongside the report.",
    severity: "Severity",
    exportNote: "Markdown rebuilds the whole report; PDF uses the browser's Print → Save as PDF and hides the app chrome.",
    sample: "Sample",
    measured: "Measured",
    status: { ok: "Measured", partial: "Partial", missing: "Missing", error: "Error" },
    tones: { positive: "Positive", neutral: "Neutral", warning: "Warning", critical: "Critical" },
    severities: { high: "High", medium: "Medium", low: "Low" },
    categories: {
      wrong_advice: "Wrong advice",
      data_bias: "Data bias",
      small_data: "Small data",
      measurement: "Measurement",
      coverage: "Coverage",
      privacy: "Privacy",
    },
    checkStatus: { pass: "Pass", warn: "Warn", fail: "Fail", skip: "Skipped" },
    methods: { tfidf: "TF-IDF", embedding: "Embedding + FAISS", transformer: "Embedding + reranker" },
    errorsLoad: "Could not load the evaluation report",
    loading: "Loading evaluation report…",
  },
};

const STATUS_TONES = { ok: "brand", partial: "harvest", missing: "neutral", error: "red" };
const CHECK_TONES = { pass: "brand", warn: "harvest", fail: "red", skip: "neutral" };
const CHECK_ICONS = { pass: CheckCircle2, warn: AlertTriangle, fail: AlertTriangle, skip: Info };

const FINDING_TONES = {
  positive: {
    className: "border-brand-200 bg-brand-50/60 dark:border-brand-800/60 dark:bg-brand-950/30",
    iconClass: "text-brand-700 dark:text-brand-300",
    Icon: CheckCircle2,
  },
  neutral: {
    className: "border-line bg-surface-2/40",
    iconClass: "text-muted",
    Icon: Info,
  },
  warning: {
    className: "border-harvest-200 bg-harvest-50/60 dark:border-harvest-800/60 dark:bg-harvest-950/30",
    iconClass: "text-harvest-700 dark:text-harvest-300",
    Icon: AlertTriangle,
  },
  critical: {
    className: "border-red-200 bg-red-50/60 dark:border-red-800/60 dark:bg-red-950/30",
    iconClass: "text-red-700 dark:text-red-300",
    Icon: ShieldAlert,
  },
};

const SEVERITY_TONES = { high: "red", medium: "harvest", low: "sky" };
const LM_LABELS = { unigram: "Unigram", bigram: "Bigram", trigram: "Trigram", fourgram: "4-gram", lstm: "LSTM" };
const INTENT_MODEL_LABELS = { tfidf_lr: "TF-IDF + LR", muril: "MuRIL" };

const OTHER_MODEL_LABELS = { crf: "CRF", transformer: "Transformer" };

function modelLabel(model) {
  return INTENT_MODEL_LABELS[model] ?? LM_LABELS[model] ?? OTHER_MODEL_LABELS[model]
    ?? (model ? model[0].toUpperCase() + model.slice(1) : "—");
}

function WarningStrip({ children }) {
  return (
    <div className="flex items-start gap-2 rounded-xl border border-harvest-200 bg-harvest-50/60 px-3 py-2.5 text-xs text-harvest-900 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
      <AlertTriangle size={15} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
      <div className="min-w-0 space-y-1 leading-relaxed">{children}</div>
    </div>
  );
}

function MiniStat({ label, value, hint }) {
  return (
    <div className="rounded-xl border border-line bg-surface-2/40 px-3 py-2.5">
      <p className="muted-label">{label}</p>
      <p className="mt-1 text-lg font-bold tabular-nums text-ink">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-muted">{hint}</p>}
    </div>
  );
}

function DistributionBars({ entries, total, color }) {
  if (!entries.length) return null;
  const max = Math.max(...entries.map(([, value]) => value), 1);
  return (
    <div className="space-y-2.5">
      {entries.map(([label, value]) => (
        <div key={label}>
          <div className="mb-1 flex items-center justify-between gap-3 text-xs">
            <span className="truncate text-ink">{label}</span>
            <span className="shrink-0 tabular-nums text-muted">
              {formatNumber(value)} · {formatPercent(total ? value / total : 0, 1)}
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
            <div className="h-full rounded-full" style={{ width: `${(value / max) * 100}%`, backgroundColor: color }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function ModuleHeading({ module, title, description, icon: Icon, c }) {
  const status = module?.status ?? "missing";
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="flex min-w-0 items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
          <Icon size={19} strokeWidth={1.9} />
        </span>
        <div className="min-w-0">
          <h2 className="font-display text-xl font-bold text-ink">{title}</h2>
          <p className="mt-0.5 max-w-3xl text-sm text-muted">{description}</p>
        </div>
      </div>
      <div className="flex max-w-full flex-col items-end gap-1">
        <Badge tone={STATUS_TONES[status] ?? "neutral"} dot>
          {c.status[status] ?? status}
        </Badge>
        {module?.source && (
          <span className="max-w-[260px] truncate font-mono text-[10px] text-muted" title={module.source}>
            {module.source}
          </span>
        )}
      </div>
    </div>
  );
}

function MissingModule({ module, c }) {
  const note = module
    ? (c === COPY.hi ? module.note_hi : module.note_en) || module.note_en || module.note_hi
    : null;
  return (
    <Card className="border-dashed">
      <EmptyState
        icon={CircleDashed}
        title={c.notMeasured}
        description={note || c.unavailable}
      />
    </Card>
  );
}

function ModuleSection({ module, title, description, icon, children, c }) {
  const measured = module && module.status !== "missing" && module.status !== "error";
  return (
    <section className="space-y-4">
      <ModuleHeading module={module} title={title} description={description} icon={icon} c={c} />
      {measured ? children : <MissingModule module={module} c={c} />}
    </section>
  );
}

export default function EvaluationReport() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [exportError, setExportError] = useState(null);
  const { data, loading, error, execute } = useRequest(evaluationSummary, {
    immediate: true,
    initialArgs: [{ include_examples: true }],
  });

  const run = () => {
    setExportError(null);
    execute({ include_examples: true }).catch(() => {});
  };

  const handleMarkdown = () => {
    if (!data) return;
    try {
      setExportError(null);
      downloadEvaluationMarkdown(data, lang);
    } catch (cause) {
      setExportError(cause instanceof Error ? cause : new Error(String(cause)));
    }
  };

  const handlePrint = () => {
    // Print in the light theme even when the app is dark, so a shared PDF is readable.
    const root = document.documentElement;
    const wasDark = root.classList.contains("dark");
    const restore = () => {
      window.removeEventListener("afterprint", restore);
      if (wasDark) {
        root.classList.add("dark");
        root.style.colorScheme = "dark";
      }
    };
    if (wasDark) {
      root.classList.remove("dark");
      root.style.colorScheme = "light";
    }
    window.addEventListener("afterprint", restore, { once: true });
    window.print();
    window.setTimeout(restore, 1500);
  };

  const modules = useMemo(
    () => Object.fromEntries((data?.modules ?? []).map((module) => [module.key, module])),
    [data],
  );

  const bestIntent = data?.intent
    ? data.intent.models.find((model) => model.model === data.intent.best_model) ?? data.intent.models[0]
    : null;
  const bestNer = data?.ner
    ? data.ner.models.find((model) => model.model === data.ner.best_model) ?? data.ner.models[0]
    : null;
  const bestRetrieval = data?.retrieval
    ? data.retrieval.methods.find((method) => method.method === data.retrieval.best_method) ?? data.retrieval.methods[0]
    : null;

  const embeddingChart = useMemo(() => {
    const probes = data?.embeddings?.probes ?? [];
    const words = [...new Set(probes.map((probe) => probe.word))];
    return words.map((word) => ({
      name: word,
      ...Object.fromEntries(
        probes
          .filter((probe) => probe.word === word)
          .map((probe) => [probe.model, Number((probe.hit_rate * 100).toFixed(1))]),
      ),
    }));
  }, [data]);

  const lmChart = (data?.lm?.models ?? []).map((model) => ({
    name: LM_LABELS[model.model] ?? model.model,
    train: model.train_perplexity,
    val: model.val_perplexity,
    test: model.test_perplexity,
  }));

  const nerChart = (data?.ner?.models ?? []).map((model) => ({
    name: modelLabel(model.model),
    precision: Number((model.micro.precision * 100).toFixed(1)),
    recall: Number((model.micro.recall * 100).toFixed(1)),
    f1: Number((model.micro.f1 * 100).toFixed(1)),
  }));

  const intentChart = (data?.intent?.models ?? []).map((model) => ({
    name: modelLabel(model.model),
    accuracy: Number((model.accuracy * 100).toFixed(1)),
    macro: Number((model.macro_f1 * 100).toFixed(1)),
  }));

  const retrievalChart = ["recall_at_1", "recall_at_3", "recall_at_5", "mrr"].map((key) => ({
    name: { recall_at_1: c.recall1, recall_at_3: c.recall3, recall_at_5: c.recall5, mrr: c.mrr }[key],
    ...Object.fromEntries((data?.retrieval?.methods ?? []).map((method) => [method.method, method[key]])),
  }));

  const styleLabels = STYLE_LABELS[lang];
  const intentLabels = INTENT_LABELS[lang];
  const categoryEntries = Object.entries(data?.corpus?.category_counts ?? {});
  const corpusTotal = categoryEntries.reduce((sum, [, value]) => sum + value, 0);
  const retrievalTypes = bestRetrieval ? Object.entries(bestRetrieval.by_type) : [];
  const methodErrors = Object.entries(data?.retrieval?.method_errors ?? {});

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={data ? data.mock : true}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={Printer} onClick={handlePrint} disabled={!data}>
              {c.exportPdf}
            </Button>
            <Button variant="secondary" size="sm" icon={Download} onClick={handleMarkdown} disabled={!data}>
              {c.exportMd}
            </Button>
            <Button variant="secondary" size="sm" icon={RefreshCw} onClick={run} disabled={loading}>
              {t("common.refresh")}
            </Button>
          </>
        }
      />

      {error && <ErrorBanner error={error} title={c.errorsLoad} onRetry={run} className="mb-5" />}
      {exportError && <ErrorBanner error={exportError} title={c.exportFailed} className="mb-5" />}

      {loading && !data ? (
        <PageLoader label={c.loading} />
      ) : data ? (
        <div className="space-y-6">
          {data.mock ? (
            <div className="flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/70 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/30 dark:text-harvest-100">
              <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
              <div>
                <p className="font-semibold">{c.mockTitle}</p>
                <p className="mt-0.5 text-xs leading-relaxed">{c.mockBody}</p>
              </div>
            </div>
          ) : data.missing_modules.length > 0 ? (
            <div className="flex items-start gap-3 rounded-2xl border border-sky-200 bg-sky-50/70 px-4 py-3 text-sm text-sky-950 dark:border-sky-800/60 dark:bg-sky-950/30 dark:text-sky-100">
              <Info size={18} className="mt-0.5 shrink-0 text-sky-700 dark:text-sky-300" />
              <div>
                <p className="font-semibold">{c.partialTitle}</p>
                <p className="mt-0.5 text-xs leading-relaxed">{c.partialBody(data.missing_modules.length)}</p>
              </div>
            </div>
          ) : null}

          <Card
            title={c.summary}
            description={c.summaryDesc}
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={data.mock ? "harvest" : "brand"}>{data.mock ? c.sample : c.measured}</Badge>
                <Badge tone="neutral">
                  {c.generated}: {formatDate(data.generated_at, lang)}
                </Badge>
              </div>
            }
          >
            <p className="max-w-5xl text-[15px] leading-relaxed text-ink">
              {lang === "hi" ? data.summary_hi : data.summary_en}
            </p>
            {data.datasets.length > 0 && (
              <>
                <p className="muted-label mt-5">{c.datasets}</p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
                  {data.datasets.map((dataset) => (
                    <div key={dataset.key} className="rounded-xl border border-line bg-surface-2/40 p-3">
                      <p className="text-[11px] leading-snug text-muted">{lang === "hi" ? dataset.label_hi : dataset.label_en}</p>
                      <p className="mt-1 text-lg font-bold tabular-nums text-ink">{formatNumber(dataset.num_examples, lang)}</p>
                    </div>
                  ))}
                </div>
              </>
            )}
          </Card>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <StatTile
              label={c.heroCorpus}
              value={data.corpus ? formatNumber(data.corpus.num_tokens, lang) : "—"}
              hint={data.corpus ? `${formatNumber(data.corpus.num_docs, lang)} ${c.docs} · ${formatNumber(data.corpus.num_sentences, lang)} ${c.sentences}` : c.unavailable}
              icon={Database}
            />
            <StatTile
              label={c.heroEmbedding}
              value={data.embeddings?.probe_hit_rate === null || data.embeddings?.probe_hit_rate === undefined ? "—" : formatPercent(data.embeddings.probe_hit_rate, 1, lang)}
              hint={data.embeddings ? `${c.randomBaseline} · ${data.embeddings.models.length} ${c.model.toLowerCase()}` : c.unavailable}
              icon={Sparkles}
              tone="earth"
            />
            <StatTile
              label={c.heroIntent}
              value={data.intent?.best_accuracy === null || data.intent?.best_accuracy === undefined ? "—" : formatPercent(data.intent.best_accuracy, 1, lang)}
              hint={data.intent ? `${bestIntent ? modelLabel(bestIntent.model) : ""} · ${formatNumber(data.intent.test_examples, lang)} ${c.testQueries}` : c.unavailable}
              icon={Target}
              tone="sky"
            />
            <StatTile
              label={c.heroNer}
              value={data.ner?.best_f1 === null || data.ner?.best_f1 === undefined ? "—" : formatDecimal(data.ner.best_f1, 3, lang)}
              hint={data.ner ? `${bestNer ? modelLabel(bestNer.model) : ""} · ${formatNumber(data.ner.test_entity_count, lang)} ${c.testEntities}` : c.unavailable}
              icon={Tags}
              tone="harvest"
            />
            <StatTile
              label={c.heroRetrieval}
              value={data.retrieval?.best_mrr === null || data.retrieval?.best_mrr === undefined ? "—" : formatDecimal(data.retrieval.best_mrr, 3, lang)}
              hint={data.retrieval ? `${bestRetrieval ? c.methods[bestRetrieval.method] ?? bestRetrieval.label : ""} · ${formatNumber(data.retrieval.eval_questions, lang)} ${c.evalQuestions}` : c.unavailable}
              icon={Search}
              tone="violet"
            />
            <StatTile
              label={c.heroLm}
              value={data.lm?.best_test_perplexity === null || data.lm?.best_test_perplexity === undefined ? "—" : formatDecimal(data.lm.best_test_perplexity, 1, lang)}
              hint={data.lm ? `${LM_LABELS[data.lm.best_model] ?? data.lm.best_model ?? ""} · ${c.lowerBetter}` : c.unavailable}
              icon={Gauge}
              tone="brand"
            />
          </div>

          <Card title={c.findings} description={c.findingsDesc}>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {data.findings.map((finding) => {
                const tone = FINDING_TONES[finding.tone] ?? FINDING_TONES.neutral;
                return (
                  <article key={finding.id} className={cn("rounded-xl border px-4 py-3", tone.className)}>
                    <div className={cn("flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.12em]", tone.iconClass)}>
                      <tone.Icon size={14} />
                      {c.tones[finding.tone] ?? finding.tone}
                    </div>
                    <h3 className="mt-1.5 text-sm font-semibold leading-snug text-ink">
                      {lang === "hi" ? finding.title_hi : finding.title_en}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-muted">
                      {lang === "hi" ? finding.body_hi : finding.body_en}
                    </p>
                  </article>
                );
              })}
            </div>
          </Card>

          <Card
            title={c.coverage}
            description={c.coverageDesc}
            actions={<Badge tone={data.missing_modules.length ? "harvest" : "brand"}>{data.available_modules}/6</Badge>}
          >
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {data.modules.map((module) => {
                const note = lang === "hi" ? module.note_hi : module.note_en;
                return (
                  <div key={module.key} className="rounded-xl border border-line bg-surface-2/30 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold text-ink">{lang === "hi" ? module.label_hi : module.label_en}</p>
                      <Badge tone={STATUS_TONES[module.status] ?? "neutral"} dot>
                        {c.status[module.status] ?? module.status}
                      </Badge>
                    </div>
                    <p className="mt-1 truncate font-mono text-[10px] text-muted" title={module.source || ""}>
                      {module.source || c.unavailable}
                    </p>
                    {module.generated_at && (
                      <p className="mt-1 text-[11px] text-muted">
                        {c.generated}: {formatDate(module.generated_at, lang)}
                      </p>
                    )}
                    {note && module.status !== "ok" && (
                      <p className="mt-2 rounded-lg bg-surface px-2 py-1.5 text-[11px] leading-relaxed text-muted">{note}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </Card>

          <div className="flex flex-wrap items-end justify-between gap-2 border-t border-line pt-6">
            <div>
              <h2 className="font-display text-xl font-bold text-ink">{c.moduleDetails}</h2>
              <p className="mt-0.5 text-sm text-muted">{c.moduleDetailsDesc}</p>
            </div>
            <Badge tone="neutral">Schema {data.schema_version}</Badge>
          </div>

          <ModuleSection
            module={modules.corpus}
            title={c.corpusTitle}
            description={c.corpusDesc}
            icon={BookOpen}
            c={c}
          >
            {data.corpus && (
              <div className="space-y-4">
                {data.corpus.warning && <WarningStrip>{data.corpus.warning}</WarningStrip>}
                <div className="grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
                  <Card title={c.corpusTitle}>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                      <MiniStat label={c.docs} value={formatNumber(data.corpus.num_docs, lang)} />
                      <MiniStat label={c.sentences} value={formatNumber(data.corpus.num_sentences, lang)} />
                      <MiniStat label={c.vocab} value={formatNumber(data.corpus.vocab_size, lang)} />
                      <MiniStat label={c.hapax} value={formatNumber(data.corpus.hapax_count, lang)} />
                      <MiniStat label={c.ttr} value={formatDecimal(data.corpus.type_token_ratio, 3, lang)} />
                      <MiniStat label={c.avgSentence} value={`${formatNumber(data.corpus.avg_sentence_len_tokens, lang)} ${c.tokens.toLowerCase()}`} />
                    </div>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <Badge tone="harvest">{c.codeMixed}: {formatPercent(data.corpus.english_or_codemixed_pct, 1, lang)}</Badge>
                      <Badge tone="sky">{c.numeric}: {formatPercent(data.corpus.numeric_token_pct, 1, lang)}</Badge>
                    </div>
                    {categoryEntries.length > 0 && (
                      <div className="mt-5 border-t border-line pt-4">
                        <p className="muted-label">{c.categoryMix}</p>
                        <div className="mt-3">
                          <DistributionBars entries={categoryEntries} total={corpusTotal} color={colors.palette[0]} />
                        </div>
                      </div>
                    )}
                  </Card>
                  <ChartCard title={c.topTerms} description={c.topTermsDesc} height={340}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={data.corpus.top_terms.map((item) => ({ name: item.item, count: item.count }))}
                        layout="vertical"
                        margin={{ top: 4, right: 24, bottom: 0, left: 12 }}
                      >
                        <CartesianGrid horizontal={false} stroke={colors.grid} />
                        <XAxis type="number" tick={{ fontSize: 11 }} stroke={colors.axis} allowDecimals={false} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "आवृत्ति (बार)", "Frequency (count)"), colors)} />
                        <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} stroke={colors.axis} label={yTitle(pick(lang, "शब्द", "Term"), colors)} />
                        <Tooltip
                          content={<ChartTooltip valueFormatter={(value) => formatNumber(value, lang)} />}
                          cursor={{ fill: colors.cursor }}
                        />
                        <Bar isAnimationActive={false} dataKey="count" name={c.tokens} fill={colors.palette[0]} radius={[0, 5, 5, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                </div>
              </div>
            )}
          </ModuleSection>

          <ModuleSection
            module={modules.embeddings}
            title={c.embTitle}
            description={c.embDesc}
            icon={Sparkles}
            c={c}
          >
            {data.embeddings && (
              <div className="space-y-4">
                {data.embeddings.warning && <WarningStrip>{data.embeddings.warning}</WarningStrip>}
                <div className="grid gap-5 xl:grid-cols-[1fr_1.15fr]">
                  <Card title={c.checks} description={c.checksDesc}>
                    <div className="flex flex-wrap gap-2">
                      {data.embeddings.models.map((model) => (
                        <div key={model.model} className="rounded-xl border border-line bg-surface-2/40 px-3 py-2">
                          <p className="text-xs font-semibold text-ink">{model.model === "fasttext" ? "FastText" : "Word2Vec"}</p>
                          <p className="mt-0.5 text-[11px] text-muted">
                            {formatNumber(model.vocab_size, lang)} {c.vocab.toLowerCase()} · {formatNumber(model.dim, lang)} {c.dim.toLowerCase()}
                          </p>
                        </div>
                      ))}
                    </div>
                    <ul className="mt-4 divide-y divide-line">
                      {data.embeddings.checks.map((check) => {
                        const Icon = CHECK_ICONS[check.status] ?? Info;
                        return (
                          <li key={check.key} className="flex gap-2.5 py-2.5">
                            <Icon size={15} className={cn("mt-0.5 shrink-0", check.status === "pass" ? "text-brand-700 dark:text-brand-300" : check.status === "fail" ? "text-red-700 dark:text-red-300" : "text-harvest-700 dark:text-harvest-300")} />
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <p className="text-xs font-semibold text-ink">{lang === "hi" ? check.label_hi : check.label_en}</p>
                                <Badge tone={CHECK_TONES[check.status] ?? "neutral"}>{c.checkStatus[check.status] ?? check.status}</Badge>
                              </div>
                              <p className="mt-0.5 text-[11px] leading-relaxed text-muted">{lang === "hi" ? check.detail_hi : check.detail_en}</p>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  </Card>
                  <ChartCard title={c.probeChart} description={c.probeChartDesc} height={340}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={embeddingChart} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                        <CartesianGrid vertical={false} stroke={colors.grid} />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} stroke={colors.axis} interval={0} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "जाँच शब्द", "Probe word"), colors)} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke={colors.axis} tickFormatter={(value) => `${value}%`} width={64} label={yTitle(pick(lang, "उसी श्रेणी के पड़ोसी (%)", "Same-category neighbours (%)"), colors)} />
                        <Tooltip content={<ChartTooltip valueFormatter={(value) => `${value}%`} />} cursor={{ fill: colors.cursor }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar isAnimationActive={false} dataKey="fasttext" name="FastText" fill={colors.palette[0]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="word2vec" name="Word2Vec" fill={colors.palette[3]} radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                </div>
                {data.embeddings.probes.length > 0 && (
                  <Card title={c.probeDetails}>
                    <DataTable
                      caption={c.probeDetails}
                      dense
                      rows={data.embeddings.probes.map((probe) => ({ ...probe, id: `${probe.model}-${probe.word}` }))}
                      columns={[
                        { key: "word", header: c.word, render: (row) => <span className="font-semibold">{row.word}</span> },
                        { key: "model", header: c.model, render: (row) => (row.model === "fasttext" ? "FastText" : "Word2Vec") },
                        { key: "category", header: c.category },
                        { key: "hit", header: c.hitRate, align: "right", render: (row) => formatPercent(row.hit_rate, 0, lang) },
                        {
                          key: "neighbours",
                          header: c.neighbours,
                          render: (row) => (
                            <span className="text-xs text-muted" title={row.neighbours.map((item) => item.word).join(", ")}>
                              {row.neighbours.slice(0, 3).map((item) => item.word).join(", ") || "—"}
                            </span>
                          ),
                        },
                      ]}
                    />
                  </Card>
                )}
              </div>
            )}
          </ModuleSection>

          <ModuleSection
            module={modules.lm}
            title={c.lmTitle}
            description={c.lmDesc}
            icon={Gauge}
            c={c}
          >
            {data.lm && (
              <div className="space-y-4">
                {data.lm.warning && <WarningStrip>{data.lm.warning}</WarningStrip>}
                <div className="grid gap-5 xl:grid-cols-[1.25fr_1fr]">
                  <ChartCard title={c.lmTitle} description={`${c.lowerBetter} · ${c.testPpl}`} height={320}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={lmChart} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                        <CartesianGrid vertical={false} stroke={colors.grid} />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} stroke={colors.axis} interval={0} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "भाषा मॉडल", "Language model"), colors)} />
                        <YAxis tick={{ fontSize: 11 }} stroke={colors.axis} width={64} label={yTitle(pick(lang, "Perplexity (कम बेहतर)", "Perplexity (lower is better)"), colors)} />
                        <Tooltip content={<ChartTooltip valueFormatter={(value) => formatDecimal(value, 1, lang)} />} cursor={{ fill: colors.cursor }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar isAnimationActive={false} dataKey="train" name={c.trainPpl} fill={colors.palette[1]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="val" name={c.valPpl} fill={colors.palette[3]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="test" name={c.testPpl} fill={colors.palette[0]} radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                  <Card title={c.split}>
                    <div className="grid grid-cols-2 gap-3">
                      <MiniStat label={c.train} value={formatNumber(data.lm.train_sentences, lang)} />
                      <MiniStat label={c.val} value={formatNumber(data.lm.val_sentences, lang)} />
                      <MiniStat label={c.test} value={formatNumber(data.lm.test_sentences, lang)} />
                      <MiniStat label={c.vocab} value={formatNumber(data.lm.vocab_size, lang)} />
                      <MiniStat label={c.oov} value={formatPercent(data.lm.test_oov_rate, 1, lang)} />
                      <MiniStat label={c.bestModel} value={LM_LABELS[data.lm.best_model] ?? data.lm.best_model ?? "—"} hint={data.lm.best_test_perplexity == null ? null : `${formatDecimal(data.lm.best_test_perplexity, 1, lang)} ${c.testPpl}`} />
                    </div>
                    {data.lm.best_epoch != null && (
                      <p className="mt-3 text-[11px] text-muted">Best LSTM epoch: {data.lm.best_epoch}</p>
                    )}
                  </Card>
                </div>
                <Card title={c.lmTitle}>
                  <DataTable
                    caption={c.lmTitle}
                    dense
                    rows={data.lm.models.map((model) => ({ ...model, id: model.model }))}
                    columns={[
                      {
                        key: "model",
                        header: c.model,
                        render: (row) => (
                          <span className="inline-flex flex-wrap items-center gap-1.5 font-semibold">
                            {LM_LABELS[row.model] ?? row.model}
                            {data.lm.best_model === row.model && <Badge tone="brand">{c.bestModel}</Badge>}
                          </span>
                        ),
                      },
                      { key: "kind", header: c.kind, render: (row) => <span className="text-xs text-muted">{row.smoothing || row.kind}</span> },
                      { key: "train", header: c.trainPpl, align: "right", render: (row) => formatDecimal(row.train_perplexity, 2, lang) },
                      { key: "val", header: c.valPpl, align: "right", render: (row) => formatDecimal(row.val_perplexity, 2, lang) },
                      {
                        key: "test",
                        header: c.testPpl,
                        align: "right",
                        render: (row) => <span className="font-semibold">{formatDecimal(row.test_perplexity, 2, lang)}</span>,
                      },
                      {
                        key: "size",
                        header: c.size,
                        align: "right",
                        render: (row) => (
                          <span className="text-xs text-muted">
                            {row.num_params ? `${formatNumber(row.num_params, lang)} params` : row.num_ngrams ? `${formatNumber(row.num_ngrams, lang)} n-grams` : "—"}
                          </span>
                        ),
                      },
                    ]}
                  />
                </Card>
              </div>
            )}
          </ModuleSection>

          <ModuleSection
            module={modules.ner}
            title={c.nerTitle}
            description={c.nerDesc}
            icon={Tags}
            c={c}
          >
            {data.ner && (
              <div className="space-y-4">
                {(data.ner.warning || data.ner.silver) && (
                  <WarningStrip>
                    {data.ner.silver && <p className="font-semibold">{c.silverNote}</p>}
                    {data.ner.warning && <p>{data.ner.warning}</p>}
                  </WarningStrip>
                )}
                <div className="grid gap-5 xl:grid-cols-[1fr_1.2fr]">
                  <ChartCard title={c.nerTitle} description={`${data.ner.test_sentences} ${c.sentences.toLowerCase()} · ${formatNumber(data.ner.test_entity_count, lang)} ${c.testEntities}`} height={320}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={nerChart} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                        <CartesianGrid vertical={false} stroke={colors.grid} />
                        <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke={colors.axis} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "NER मॉडल", "NER model"), colors)} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke={colors.axis} tickFormatter={(value) => `${value}%`} width={64} label={yTitle(pick(lang, "स्कोर (%)", "Score (%)"), colors)} />
                        <Tooltip content={<ChartTooltip valueFormatter={(value) => `${value}%`} />} cursor={{ fill: colors.cursor }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar isAnimationActive={false} dataKey="precision" name={c.precision} fill={colors.palette[3]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="recall" name={c.recall} fill={colors.palette[1]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="f1" name={c.f1} fill={colors.palette[0]} radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                  <Card title={c.nerTitle} description={`${data.ner.test_sentences} ${c.sentences.toLowerCase()} · ${formatNumber(data.ner.test_entity_count, lang)} ${c.testEntities}`}>
                    <DataTable
                      caption={c.nerTitle}
                      dense
                      rows={data.ner.models.map((model) => ({ ...model, id: model.model }))}
                      columns={[
                        {
                          key: "model",
                          header: c.model,
                          render: (row) => (
                            <span className="inline-flex flex-wrap items-center gap-1.5 font-semibold">
                              {modelLabel(row.model)}
                              {data.ner.best_model === row.model && <Badge tone="brand">{c.f1}</Badge>}
                            </span>
                          ),
                        },
                        { key: "precision", header: c.precision, align: "right", render: (row) => formatDecimal(row.micro.precision, 3, lang) },
                        { key: "recall", header: c.recall, align: "right", render: (row) => formatDecimal(row.micro.recall, 3, lang) },
                        {
                          key: "f1",
                          header: c.f1,
                          align: "right",
                          render: (row) => <span className="font-semibold">{formatDecimal(row.micro.f1, 3, lang)}</span>,
                        },
                        { key: "macro", header: c.macroF1, align: "right", render: (row) => formatDecimal(row.macro_f1, 3, lang) },
                        { key: "token", header: c.tokenAcc, align: "right", render: (row) => formatDecimal(row.token_accuracy, 3, lang) },
                      ]}
                    />
                    <p className="mt-3 text-[11px] leading-relaxed text-muted">
                      {data.ner.silver ? c.silverNote : `${Object.keys(data.ner.label_counts).length} NER labels · ${formatNumber(data.ner.num_entities, lang)} ${c.testEntities}`}
                    </p>
                  </Card>
                </div>
              </div>
            )}
          </ModuleSection>

          <ModuleSection
            module={modules.intent}
            title={c.intentTitle}
            description={c.intentDesc}
            icon={Target}
            c={c}
          >
            {data.intent && (
              <div className="space-y-4">
                {data.intent.warning && <WarningStrip>{data.intent.warning}</WarningStrip>}
                <div className="grid gap-5 xl:grid-cols-[1fr_1.2fr]">
                  <ChartCard title={c.intentTitle} description={`${formatNumber(data.intent.num_examples, lang)} ${c.testQueries} · ${formatNumber(data.intent.test_examples, lang)} test`} height={320}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={intentChart} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                        <CartesianGrid vertical={false} stroke={colors.grid} />
                        <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke={colors.axis} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "इरादा मॉडल", "Intent model"), colors)} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke={colors.axis} tickFormatter={(value) => `${value}%`} width={64} label={yTitle(pick(lang, "स्कोर (%)", "Score (%)"), colors)} />
                        <Tooltip content={<ChartTooltip valueFormatter={(value) => `${value}%`} />} cursor={{ fill: colors.cursor }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar isAnimationActive={false} dataKey="accuracy" name={c.accuracy} fill={colors.palette[0]} radius={[4, 4, 0, 0]} />
                        <Bar isAnimationActive={false} dataKey="macro" name={c.macroF1} fill={colors.palette[4]} radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                  <Card title={c.intentTitle} description={`${formatNumber(data.intent.test_examples, lang)} ${c.testQueries}`}>
                    <DataTable
                      caption={c.intentTitle}
                      dense
                      rows={data.intent.models.map((model) => ({ ...model, id: model.model }))}
                      columns={[
                        {
                          key: "model",
                          header: c.model,
                          render: (row) => (
                            <span className="inline-flex flex-wrap items-center gap-1.5 font-semibold">
                              {modelLabel(row.model)}
                              {data.intent.best_model === row.model && <Badge tone="brand">{c.accuracy}</Badge>}
                            </span>
                          ),
                        },
                        { key: "accuracy", header: c.accuracy, align: "right", render: (row) => <span className="font-semibold">{formatPercent(row.accuracy, 1, lang)}</span> },
                        { key: "macro", header: c.macroF1, align: "right", render: (row) => formatDecimal(row.macro_f1, 3, lang) },
                        {
                          key: "cv",
                          header: c.cv,
                          align: "right",
                          render: (row) => (row.cv_accuracy == null ? "—" : `${formatPercent(row.cv_accuracy, 1, lang)}${row.cv_std == null ? "" : ` ± ${formatDecimal(row.cv_std * 100, 1, lang)}`}`),
                        },
                        ...Object.keys(data.intent.style_counts).map((style) => ({
                          key: `style-${style}`,
                          header: styleLabels[style] ?? style,
                          align: "right",
                          render: (row) => (style in row.accuracy_by_style ? formatPercent(row.accuracy_by_style[style], 0, lang) : "—"),
                        })),
                      ]}
                    />
                  </Card>
                </div>
                <div className="grid gap-5 xl:grid-cols-2">
                  <Card title={c.perClass}>
                    <DataTable
                      caption={c.perClass}
                      dense
                      rows={(bestIntent?.per_class ?? []).map((row) => ({ ...row, id: row.label }))}
                      columns={[
                        { key: "label", header: c.intentTitle, render: (row) => <span className="font-semibold">{intentLabels[row.label] ?? row.label}</span> },
                        { key: "support", header: c.support, align: "right", render: (row) => formatNumber(row.support, lang) },
                        { key: "precision", header: c.precision, align: "right", render: (row) => formatDecimal(row.precision, 2, lang) },
                        { key: "recall", header: c.recall, align: "right", render: (row) => formatDecimal(row.recall, 2, lang) },
                        { key: "f1", header: c.f1, align: "right", render: (row) => <span className="font-semibold">{formatDecimal(row.f1, 2, lang)}</span> },
                      ]}
                    />
                  </Card>
                  <Card title={c.confusion} description={c.confusionDesc}>
                    {data.confusion.labels.length ? (
                      <ConfusionHeatmap
                        confusion={data.confusion}
                        lang={lang}
                        corner={c.trueLabel}
                        formatLabel={(label) => intentLabels[label] ?? label}
                      />
                    ) : (
                      <EmptyState compact icon={CircleDashed} title={c.unavailable} description={c.confusionDesc} />
                    )}
                  </Card>
                </div>
              </div>
            )}
          </ModuleSection>

          <ModuleSection
            module={modules.retrieval}
            title={c.retTitle}
            description={c.retDesc}
            icon={Search}
            c={c}
          >
            {data.retrieval && (
              <div className="space-y-4">
                {data.retrieval.warning && <WarningStrip>{data.retrieval.warning}</WarningStrip>}
                {methodErrors.length > 0 && (
                  <WarningStrip>
                    <p className="font-semibold">{c.methodErrors}</p>
                    {methodErrors.map(([method, message]) => (
                      <p key={method}><span className="font-semibold">{c.methods[method] ?? method}:</span> {message}</p>
                    ))}
                  </WarningStrip>
                )}
                <div className="grid gap-5 xl:grid-cols-[1.2fr_1fr]">
                  <ChartCard title={c.retTitle} description={`${formatNumber(data.retrieval.eval_questions, lang)} ${c.evalQuestions} · ${formatNumber(data.retrieval.num_entries, lang)} ${c.kbEntries}`} height={320}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={retrievalChart} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                        <CartesianGrid vertical={false} stroke={colors.grid} />
                        <XAxis dataKey="name" tick={{ fontSize: 11 }} stroke={colors.axis} interval={0} height={X_TITLE_HEIGHT} label={xTitle(pick(lang, "मेट्रिक", "Metric"), colors)} />
                        <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} stroke={colors.axis} width={64} label={yTitle(pick(lang, "स्कोर (0-1, अधिक बेहतर)", "Score (0-1, higher is better)"), colors)} />
                        <Tooltip content={<ChartTooltip valueFormatter={(value) => formatDecimal(value, 3, lang)} />} cursor={{ fill: colors.cursor }} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        {data.retrieval.methods.map((method, index) => (
                          <Bar
                            key={method.method}
                            isAnimationActive={false}
                            dataKey={method.method}
                            name={c.methods[method.method] ?? method.label}
                            fill={colors.palette[[3, 0, 4][index] ?? index]}
                            radius={[4, 4, 0, 0]}
                          />
                        ))}
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                  <Card title={c.retTitle} description={`${formatNumber(data.retrieval.num_entries, lang)} ${c.kbEntries} · ${formatNumber(data.retrieval.eval_questions, lang)} ${c.evalQuestions}`}>
                    <DataTable
                      caption={c.retTitle}
                      dense
                      rows={data.retrieval.methods.map((method) => ({ ...method, id: method.method }))}
                      columns={[
                        {
                          key: "method",
                          header: c.method,
                          render: (row) => (
                            <span className="inline-flex flex-wrap items-center gap-1.5 font-semibold">
                              {c.methods[row.method] ?? row.label}
                              {data.retrieval.best_method === row.method && <Badge tone="brand"><Trophy size={10} /></Badge>}
                            </span>
                          ),
                        },
                        { key: "r1", header: c.recall1, align: "right", render: (row) => formatDecimal(row.recall_at_1, 2, lang) },
                        { key: "r3", header: c.recall3, align: "right", render: (row) => formatDecimal(row.recall_at_3, 2, lang) },
                        { key: "r5", header: c.recall5, align: "right", render: (row) => formatDecimal(row.recall_at_5, 2, lang) },
                        { key: "mrr", header: c.mrr, align: "right", render: (row) => <span className="font-semibold">{formatDecimal(row.mrr, 3, lang)}</span> },
                        {
                          key: "latency",
                          header: c.latency,
                          align: "right",
                          render: (row) => `${formatDecimal(row.p50_ms, 1, lang)} / ${formatDecimal(row.p95_ms, 1, lang)} ms`,
                        },
                      ]}
                    />
                    <p className="mt-3 text-[11px] text-muted">
                      {[data.retrieval.encoder, data.retrieval.reranker, data.retrieval.index].filter(Boolean).join(" · ") || c.unavailable}
                    </p>
                  </Card>
                </div>
                {bestRetrieval && retrievalTypes.length > 0 && (
                  <Card title={`${c.byType} — ${c.methods[bestRetrieval.method] ?? bestRetrieval.label}`} description={c.byTypeDesc}>
                    <DataTable
                      caption={c.byType}
                      dense
                      rows={retrievalTypes.map(([type]) => ({ id: type, type }))}
                      columns={[
                        { key: "type", header: c.type, render: (row) => <span className="font-semibold">{row.type}</span> },
                        { key: "n", header: "n", align: "right", render: (row) => formatNumber(bestRetrieval.by_type[row.type]?.n ?? 0, lang) },
                        { key: "r1", header: c.recall1, align: "right", render: (row) => formatDecimal(bestRetrieval.by_type[row.type]?.recall_at_1 ?? 0, 2, lang) },
                        { key: "r3", header: c.recall3, align: "right", render: (row) => formatDecimal(bestRetrieval.by_type[row.type]?.recall_at_3 ?? 0, 2, lang) },
                        { key: "r5", header: c.recall5, align: "right", render: (row) => formatDecimal(bestRetrieval.by_type[row.type]?.recall_at_5 ?? 0, 2, lang) },
                        { key: "mrr", header: c.mrr, align: "right", render: (row) => formatDecimal(bestRetrieval.by_type[row.type]?.mrr ?? 0, 2, lang) },
                      ]}
                    />
                  </Card>
                )}
              </div>
            )}
          </ModuleSection>

          <Card title={`${c.errors} (${data.error_examples.length})`} description={c.errorsDesc}>
            {data.error_examples.length ? (
              <div className="grid gap-3 md:grid-cols-2">
                {data.error_examples.map((example, index) => (
                  <article key={`${example.task}-${index}`} className="rounded-xl border border-line bg-surface-2/30 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge tone={example.task === "retrieval" ? "harvest" : "sky"}>
                        {example.task === "retrieval" ? c.retTitle : c.intentTitle}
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
              <EmptyState icon={CheckCircle2} title={c.noErrors} description={c.errorsDesc} />
            )}
          </Card>

          <Card title={c.limits} description={c.limitsDesc}>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {data.limitations.map((limitation) => (
                <article key={limitation.key} className="rounded-xl border border-line bg-surface-2/30 p-3.5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <h3 className="text-sm font-semibold text-ink">{lang === "hi" ? limitation.title_hi : limitation.title_en}</h3>
                    <Badge tone={SEVERITY_TONES[limitation.severity] ?? "neutral"}>
                      {c.severities[limitation.severity] ?? limitation.severity}
                    </Badge>
                  </div>
                  <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                    {c.categories[limitation.category] ?? limitation.category}
                  </p>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted">
                    {lang === "hi" ? limitation.body_hi : limitation.body_en}
                  </p>
                </article>
              ))}
            </div>
          </Card>

          <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-line bg-surface-2/40 px-4 py-3 text-xs text-muted">
            <Info size={15} className="shrink-0" />
            <span>{c.exportNote}</span>
            <span className="ml-auto inline-flex flex-wrap items-center gap-2 font-mono text-[10px]">
              <Layers size={12} />
              {data.mock ? c.sample : c.measured} · {c.generated} {formatDate(data.generated_at, lang)} · Schema {data.schema_version}
            </span>
          </div>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}
    </>
  );
}
