import { useMemo, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  AlignLeft,
  BookOpen,
  CaseSensitive,
  CheckCircle2,
  Download,
  Files,
  Fingerprint,
  Info,
  Lightbulb,
  RefreshCw,
  Search,
  Upload,
  X,
} from "lucide-react";
import { corpusAnalyze, corpusStats } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../lib/chartTheme.js";
import { cn } from "../lib/cn.js";
import { formatDecimal, formatNumber, formatPercent } from "../lib/format.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import StatTile from "../components/StatTile.jsx";
import ChartCard from "../components/ChartCard.jsx";
import DataTable from "../components/DataTable.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader, { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import Badge from "../components/Badge.jsx";
import { Field, SegmentedControl, Select, TextInput, Toggle } from "../components/controls.jsx";
import ChartTooltip from "../components/ChartTooltip.jsx";

const PAGE = getPage("corpus");

const COPY = {
  hi: {
    title: "कॉर्पस विश्लेषण",
    subtitle: "कॉर्पस की मात्रा, शब्दावली, Zipf वितरण, कवरेज, लंबाई वितरण और कोड-मिक्सिंग एक ही डैशबोर्ड में देखें।",
    filters: "फ़िल्टर",
    category: "श्रेणी",
    source: "स्रोत",
    topN: "शीर्ष N",
    ngram: "n-gram",
    removeStopwords: "स्टॉपवर्ड हटाएँ",
    removeHint: "आवृत्ति सूची से के, की, में जैसे शब्द हटाएँ।",
    apply: "विश्लेषण लागू करें",
    reset: "रीसेट",
    docs: "दस्तावेज़",
    tokens: "कुल टोकन",
    vocab: "टाइप / शब्दावली",
    ttr: "टाइप-टोकन अनुपात",
    sentences: "वाक्य",
    hapax: "एक बार आने वाले शब्द",
    avgDoc: "औसत दस्तावेज़ लंबाई",
    avgSentence: "औसत वाक्य लंबाई",
    median: "माध्यिका",
    p90: "p90",
    mean: "औसत",
    topTokens: "सबसे आम शब्द",
    topTokensNote: "स्टॉपवर्ड हटाने पर सामग्री-शब्दों की सूची अधिक उपयोगी होती है।",
    topNgrams: "सबसे आम n-gram",
    zipf: "Zipf वितरण",
    zipfNote: "दोनों अक्ष लघुगणकीय हैं; सीधी रेखा प्राकृतिक भाषा के Zipf नियम का संकेत देती है।",
    coverage: "कवरेज वक्र",
    coverageNote: "10%, 25%, 50%, 90% और 95% टोकन कवर करने के लिए कितने टाइप चाहिए।",
    coverageTypes: "आवश्यक टाइप",
    coverageShare: "कवरेज",
    sentenceHist: "वाक्य लंबाई वितरण",
    sentenceHistNote: "वाक्यों में टोकन की संख्या।",
    wordHist: "शब्द लंबाई वितरण",
    wordHistNote: "टोकन में अक्षरों की संख्या।",
    tokenShare: "टोकन लिपि हिस्सा",
    tokenShareNote: "हर शब्द-टोकन को देवनागरी, लैटिन/अंग्रेज़ी या अंकीय के रूप में वर्गीकृत किया गया है।",
    devanagari: "देवनागरी",
    latin: "लैटिन / अंग्रेज़ी",
    latinShort: "लैटिन",
    numeric: "अंकीय",
    units: "इकाइयाँ और रसायन",
    unitsNote: "माप-इकाइयाँ और कीटनाशक/उर्वरक नाम।",
    chemicals: "रसायन",
    vocabulary: "शब्दावली तालिका",
    vocabularyNote: "पूरी शब्दावली से खोजें; तालिका पहले 50 मिलान दिखाती है।",
    searchPlaceholder: "शब्द खोजें…",
    noMatches: "कोई शब्द नहीं मिला",
    showing: "दिखा रहे हैं",
    rank: "रैंक",
    token: "टोकन",
    count: "आवृत्ति",
    observations: "अवलोकन",
    observationsNote: "आँकड़ों से अपने-आप बने सरल निष्कर्ष।",
    obsVocabulary: "शब्दावली की समृद्धि",
    obsCoverage: "कवरेज संकेंद्रण",
    obsUnits: "इकाई-भारी पाठ",
    obsUnitsLight: "इकाइयाँ और माप",
    obsNumeric: "खुराक के अंक",
    obsCodeMix: "कोड-मिक्सिंग",
    codeMixing: "कोड-मिक्सिंग",
    obsSentence: "वाक्य लंबाई",
    obsComparison: "कॉर्पस तुलना",
    obsUpload: "अपलोड की गई फ़ाइल",
    obsMock: "नमूना डेटा",
    comparisonTitle: "दूसरे कॉर्पस से तुलना",
    comparisonDescription: "किसी दूसरे कॉर्पस की stats.json फ़ाइल अपलोड करें, जैसे सामान्य समाचार पाठ।",
    comparisonTableTitle: "तुलना मेट्रिक्स",
    compareFile: "stats.json चुनें",
    comparisonError: "यह मान्य कॉर्पस stats.json नहीं है।",
    comparisonLoaded: "तुलना फ़ाइल लोड हुई",
    clear: "हटाएँ",
    metric: "मेट्रिक",
    current: "यह कॉर्पस",
    comparison: "तुलना कॉर्पस",
    delta: "अंतर",
    uploadTitle: "नई टेक्स्ट फ़ाइल का विश्लेषण",
    uploadDescription: "एक .txt या .md फ़ाइल अपलोड करें; असली pipeline चलेगी और सभी चार्ट ताज़ा होंगे।",
    uploadHint: ".txt / .md · अधिकतम 2 MB",
    chooseFile: "फ़ाइल चुनें",
    uploading: "विश्लेषण हो रहा है…",
    uploadedFile: "अपलोड की गई फ़ाइल",
    uploadError: "फ़ाइल का विश्लेषण नहीं हो सका",
    clearUpload: "कॉर्पस पर लौटें",
    exportPng: "चार्ट PNG में निर्यात करें",
    exporting: "PNG बन रहा है…",
    exportError: "PNG नहीं बन सका",
    exportSubtitle: "कॉर्पस विश्लेषण रिपोर्ट",
    codeMixed: "कोड-मिक्स्ड उदाहरण",
    noCodeMixed: "इस कॉर्पस में कोड-मिक्स्ड वाक्य नहीं मिले।",
    categories: "श्रेणी विभाजन",
    sources: "स्रोत विभाजन",
    all: "सभी",
    note: "यह नमूना कॉर्पस आँकड़े हैं; असली कॉर्पस लोड होने पर वही contract भर जाएगा।",
    realNote: "ये आँकड़े data/cleaned/stats.json से आए हैं।",
    uploadedNote: "ये आँकड़े अपलोड की गई फ़ाइल से असली pipeline द्वारा बने हैं।",
    generatedAt: "बनाया गया",
    loading: "कॉर्पस आँकड़े लोड हो रहे हैं…",
    error: "कॉर्पस आँकड़े नहीं मिल सके",
  },
  en: {
    title: "Corpus analysis",
    subtitle: "Corpus size, vocabulary, Zipf distribution, coverage, length distributions and code-mixing in one dashboard.",
    filters: "Filters",
    category: "Category",
    source: "Source",
    topN: "Top N",
    ngram: "n-gram",
    removeStopwords: "Remove stopwords",
    removeHint: "Drop function words such as के, की, में from frequency lists.",
    apply: "Run analysis",
    reset: "Reset",
    docs: "Documents",
    tokens: "Total tokens",
    vocab: "Types / vocabulary",
    ttr: "Type-token ratio",
    sentences: "Sentences",
    hapax: "Hapax terms",
    avgDoc: "Avg document length",
    avgSentence: "Avg sentence length",
    median: "median",
    p90: "p90",
    mean: "mean",
    topTokens: "Most frequent terms",
    topTokensNote: "Removing stopwords makes the content-word list more useful.",
    topNgrams: "Top n-grams",
    zipf: "Zipf distribution",
    zipfNote: "Both axes are logarithmic; a straight line is the expected Zipf signature.",
    coverage: "Coverage curve",
    coverageNote: "How many types are needed to cover 10%, 25%, 50%, 90% and 95% of tokens.",
    coverageTypes: "Types needed",
    coverageShare: "Coverage",
    sentenceHist: "Sentence-length distribution",
    sentenceHistNote: "Number of tokens per sentence.",
    wordHist: "Word-length distribution",
    wordHistNote: "Number of characters per token.",
    tokenShare: "Token script share",
    tokenShareNote: "Every word token is classified as Devanagari, Latin/English or numeric.",
    devanagari: "Devanagari",
    latin: "Latin / English",
    latinShort: "Latin",
    numeric: "Numeric",
    units: "Units and chemicals",
    unitsNote: "Measurement units and pesticide/fertiliser names.",
    chemicals: "Chemicals",
    vocabulary: "Vocabulary table",
    vocabularyNote: "Search the full vocabulary; the table shows the first 50 matches.",
    searchPlaceholder: "Search a word…",
    noMatches: "No matching words",
    showing: "Showing",
    rank: "Rank",
    token: "Token",
    count: "Count",
    observations: "Observations",
    observationsNote: "Plain-language findings generated from the statistics.",
    obsVocabulary: "Vocabulary richness",
    obsCoverage: "Coverage concentration",
    obsUnits: "Unit-heavy text",
    obsUnitsLight: "Units and measures",
    obsNumeric: "Dosage numbers",
    obsCodeMix: "Code-mixing",
    codeMixing: "Code-mixing",
    obsSentence: "Sentence length",
    obsComparison: "Corpus comparison",
    obsUpload: "Uploaded file",
    obsMock: "Sample data",
    comparisonTitle: "Compare with another corpus",
    comparisonDescription: "Upload another corpus stats.json, for example general news text.",
    comparisonTableTitle: "Comparison metrics",
    compareFile: "Choose stats.json",
    comparisonError: "This is not a valid corpus stats.json.",
    comparisonLoaded: "Comparison file loaded",
    clear: "Clear",
    metric: "Metric",
    current: "This corpus",
    comparison: "Comparison corpus",
    delta: "Delta",
    uploadTitle: "Analyse a new text file",
    uploadDescription: "Upload a .txt or .md file; the real pipeline runs and every chart refreshes.",
    uploadHint: ".txt / .md · 2 MB max",
    chooseFile: "Choose file",
    uploading: "Analysing…",
    uploadedFile: "Uploaded file",
    uploadError: "Could not analyse the file",
    clearUpload: "Back to corpus",
    exportPng: "Export charts as PNG",
    exporting: "Building PNG…",
    exportError: "Could not build the PNG",
    exportSubtitle: "Corpus analysis report",
    codeMixed: "Code-mixed examples",
    noCodeMixed: "No code-mixed sentences were found in this corpus.",
    categories: "Category mix",
    sources: "Source mix",
    all: "All",
    note: "These are sample corpus statistics; the same contract will carry the real corpus once loaded.",
    realNote: "These statistics are served from data/cleaned/stats.json.",
    uploadedNote: "These statistics were produced by the real pipeline from the uploaded file.",
    generatedAt: "Generated",
    loading: "Loading corpus statistics…",
    error: "Could not load corpus statistics",
  },
};

const CATEGORIES = ["disease", "price", "scheme", "weather", "general"];
const SOURCES = ["KVK", "ICAR", "कृषि मंत्रालय/PIB", "Agmarknet"];
const DEFAULT_FILTERS = { category: null, source: null, top_n: 10, remove_stopwords: true, ngram: 2 };

const OBS_TONES = {
  good: {
    className: "border-brand-200 bg-brand-50/60 dark:border-brand-800/60 dark:bg-brand-950/30",
    iconClass: "text-brand-700 dark:text-brand-300",
    Icon: CheckCircle2,
  },
  warn: {
    className: "border-harvest-200 bg-harvest-50/60 dark:border-harvest-800/60 dark:bg-harvest-950/30",
    iconClass: "text-harvest-700 dark:text-harvest-300",
    Icon: AlertTriangle,
  },
  info: {
    className: "border-sky-200 bg-sky-50/60 dark:border-sky-800/60 dark:bg-sky-950/30",
    iconClass: "text-sky-700 dark:text-sky-300",
    Icon: Lightbulb,
  },
  neutral: {
    className: "border-line bg-surface-2/40",
    iconClass: "text-muted",
    Icon: Info,
  },
};

function ShareBar({ label, value, color, lang = "en" }) {
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="font-semibold tabular-nums text-ink">{formatPercent(value, 1, lang)}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-surface-2">
        <div className="h-full rounded-full" style={{ width: `${Math.min(100, value * 100)}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}

function MiniFreqList({ items, color, empty }) {
  if (!items?.length) return <p className="text-sm text-muted">{empty}</p>;
  const max = Math.max(...items.map((item) => item.count), 1);
  return (
    <ul className="space-y-2.5">
      {items.map((item) => (
        <li key={item.item}>
          <div className="mb-1 flex items-center justify-between gap-3 text-xs">
            <span className="truncate font-medium text-ink">{item.item}</span>
            <span className="shrink-0 tabular-nums text-muted">{formatNumber(item.count)}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
            <div className="h-full rounded-full" style={{ width: `${(item.count / max) * 100}%`, backgroundColor: color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function CountList({ entries, color, empty }) {
  if (!entries?.length) return <p className="text-sm text-muted">{empty}</p>;
  const max = Math.max(...entries.map(([, value]) => value), 1);
  return (
    <ul className="space-y-2">
      {entries.map(([name, value]) => (
        <li key={name}>
          <div className="mb-1 flex items-center justify-between gap-3 text-xs">
            <span className="truncate text-ink">{name}</span>
            <span className="shrink-0 tabular-nums text-muted">{formatNumber(value)}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
            <div className="h-full rounded-full" style={{ width: `${(value / max) * 100}%`, backgroundColor: color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function buildFindings({ view, comparison, lang, isUpload, uploadName, c }) {
  if (!view) return [];
  const findings = [];
  const num = (value) => formatNumber(value, lang);
  const pct = (value, digits = 1) => formatPercent(value, digits, lang);
  const decimal = (value, digits = 2) => formatDecimal(value, digits, lang);

  const hapaxShare = view.vocab_size ? view.hapax_count / view.vocab_size : 0;
  const unitTotal = (view.top_units ?? []).reduce((sum, item) => sum + item.count, 0);
  const unitShare = view.num_tokens ? unitTotal / view.num_tokens : 0;
  const topUnits = (view.top_units ?? []).slice(0, 3).map((item) => item.item).join(", ");
  const coverage10 = view.coverage_curve?.[0];
  const coverage50 = view.coverage_curve?.[2];
  const sentenceSummary = view.sentence_length_summary;
  const tokenShare = view.token_script_share ?? view.script_share;
  const codeMixedExamples = view.code_mixed_examples ?? [];

  findings.push({
    tone: "info",
    title: c.obsVocabulary,
    body: lang === "hi"
      ? `${num(view.num_tokens)} टोकन में ${num(view.vocab_size)} अलग टाइप हैं (TTR ${decimal(view.type_token_ratio)})। ${num(view.hapax_count)} शब्द (शब्दावली का ${pct(hapaxShare)}) केवल एक बार आते हैं।`
      : `${num(view.num_tokens)} tokens use ${num(view.vocab_size)} distinct types (TTR ${decimal(view.type_token_ratio)}). ${num(view.hapax_count)} terms (${pct(hapaxShare)} of the vocabulary) occur only once.`,
  });

  if (coverage10 && coverage50) {
    findings.push({
      tone: "info",
      title: c.obsCoverage,
      body: lang === "hi"
        ? `सिर्फ ${num(coverage10.types)} टाइप सभी टोकन का 10% कवर करते हैं; 50% तक पहुँचने के लिए ${num(coverage50.types)} टाइप चाहिए।`
        : `Only ${num(coverage10.types)} types cover 10% of all tokens; reaching 50% needs ${num(coverage50.types)} types.`,
    });
  }

  findings.push({
    tone: unitShare >= 0.05 ? "warn" : "neutral",
    title: unitShare >= 0.05 ? c.obsUnits : c.obsUnitsLight,
    body: lang === "hi"
      ? `इकाई/माप शब्द (${topUnits}) सभी टोकन का ${pct(unitShare)} हैं।${unitShare >= 0.05 ? " खुराक और मात्रा वाले निर्देश पाठ को इकाई-भारी बनाते हैं।" : " माप-आधारित सलाह सीमित है।"}`
      : `Unit and measure terms (${topUnits}) make up ${pct(unitShare)} of all tokens.${unitShare >= 0.05 ? " Dosage and quantity instructions make the text unit-heavy." : " Measurement-heavy advice is limited."}`,
  });

  findings.push({
    tone: view.numeric_token_pct >= 0.05 ? "warn" : "neutral",
    title: c.obsNumeric,
    body: lang === "hi"
      ? `${pct(view.numeric_token_pct)} टोकन में अंक हैं। 2.5, 19:19:19 जैसी खुराकें अलग-अलग दुर्लभ टाइप बनाकर शब्दावली बढ़ाती हैं।`
      : `${pct(view.numeric_token_pct)} of tokens contain digits. Dosage forms such as 2.5 or 19:19:19 create many rare types and inflate the vocabulary.`,
  });

  findings.push({
    tone: view.english_or_codemixed_pct >= 0.02 ? "warn" : "neutral",
    title: c.obsCodeMix,
    body: lang === "hi"
      ? `${pct(view.english_or_codemixed_pct)} टोकन में लैटिन अक्षर हैं; ${pct(tokenShare.latin)} टोकन लैटिन लिपि वाले हैं। ${codeMixedExamples.length ? `उदाहरण: ${codeMixedExamples[0]}` : "कोड-मिक्स्ड उदाहरण नहीं मिले।"}`
      : `${pct(view.english_or_codemixed_pct)} of tokens contain Latin characters; ${pct(tokenShare.latin)} of tokens are Latin-script tokens. ${codeMixedExamples.length ? `Example: ${codeMixedExamples[0]}` : "No code-mixed examples found."}`,
  });

  if (sentenceSummary) {
    findings.push({
      tone: sentenceSummary.mean > 25 ? "warn" : "neutral",
      title: c.obsSentence,
      body: lang === "hi"
        ? `औसत वाक्य ${num(sentenceSummary.mean)} टोकन का है; 90% वाक्य ${num(sentenceSummary.p90)} टोकन या छोटे हैं (सबसे लंबा ${num(sentenceSummary.max)}).`
        : `The average sentence is ${num(sentenceSummary.mean)} tokens; 90% are ${num(sentenceSummary.p90)} tokens or shorter (longest ${num(sentenceSummary.max)}).`,
    });
  }

  if (comparison) {
    const other = comparison.stats;
    const tokenChange = other.num_tokens ? (view.num_tokens - other.num_tokens) / other.num_tokens : null;
    const sentenceChange = other.avg_sentence_len_tokens
      ? (view.avg_sentence_len_tokens - other.avg_sentence_len_tokens) / other.avg_sentence_len_tokens
      : null;
    const numericOther = Number(other.numeric_token_pct ?? 0);
    const codeOther = Number(other.english_or_codemixed_pct ?? 0);
    findings.push({
      tone: "info",
      title: c.obsComparison,
      body: lang === "hi"
        ? `${comparison.filename} की तुलना में: ${tokenChange === null ? "" : `${pct(Math.abs(tokenChange))} ${tokenChange >= 0 ? "अधिक" : "कम"} टोकन, `}TTR ${decimal(view.type_token_ratio)} बनाम ${decimal(Number(other.type_token_ratio ?? 0))}, ${sentenceChange === null ? "" : `${pct(Math.abs(sentenceChange))} ${sentenceChange >= 0 ? "लंबे" : "छोटे"} वाक्य, `}अंकीय टोकन ${pct(view.numeric_token_pct)} बनाम ${pct(numericOther)}, कोड-मिक्स ${pct(view.english_or_codemixed_pct)} बनाम ${pct(codeOther)}।`
        : `Compared with ${comparison.filename}: ${tokenChange === null ? "" : `${pct(Math.abs(tokenChange))} ${tokenChange >= 0 ? "more" : "fewer"} tokens, `}TTR ${decimal(view.type_token_ratio)} vs ${decimal(Number(other.type_token_ratio ?? 0))}, ${sentenceChange === null ? "" : `${pct(Math.abs(sentenceChange))} ${sentenceChange >= 0 ? "longer" : "shorter"} sentences, `}numeric tokens ${pct(view.numeric_token_pct)} vs ${pct(numericOther)}, and code-mixing ${pct(view.english_or_codemixed_pct)} vs ${pct(codeOther)}.`,
    });
  }

  if (isUpload) {
    findings.push({
      tone: "good",
      title: c.obsUpload,
      body: lang === "hi"
        ? `${uploadName} को असली pipeline से विश्लेषित किया गया है; नीचे के सभी चार्ट इसी फ़ाइल के हैं।`
        : `${uploadName} was analysed with the real pipeline; every chart below reflects this uploaded file.`,
    });
  } else if (view.mock) {
    findings.push({
      tone: "neutral",
      title: c.obsMock,
      body: lang === "hi"
        ? "ये नमूना आँकड़े हैं। असली कॉर्पस के लिए USE_MOCK_CORPUS=false करें या ऊपर से फ़ाइल अपलोड करें।"
        : "These are sample statistics. Set USE_MOCK_CORPUS=false or upload a file above to analyse real text.",
    });
  }

  return findings;
}

function comparisonRows(view, comparison, lang, c) {
  if (!view || !comparison) return [];
  const other = comparison.stats;
  const format = (kind, value) => {
    if (kind === "percent") return formatPercent(Number(value ?? 0), 1, lang);
    if (kind === "decimal") return formatDecimal(Number(value ?? 0), 2, lang);
    return formatNumber(Number(value ?? 0), lang);
  };
  const definitions = [
    { id: "tokens", metric: c.tokens, current: view.num_tokens, other: other.num_tokens, kind: "number" },
    { id: "types", metric: c.vocab, current: view.vocab_size, other: other.vocab_size, kind: "number" },
    { id: "ttr", metric: c.ttr, current: view.type_token_ratio, other: other.type_token_ratio, kind: "decimal" },
    { id: "sentence", metric: c.avgSentence, current: view.avg_sentence_len_tokens, other: other.avg_sentence_len_tokens, kind: "number" },
    { id: "numeric", metric: c.numeric, current: view.numeric_token_pct, other: other.numeric_token_pct, kind: "percent" },
    { id: "codemix", metric: c.codeMixing, current: view.english_or_codemixed_pct, other: other.english_or_codemixed_pct, kind: "percent" },
  ];
  return definitions.map((row) => {
    const current = Number(row.current ?? 0);
    const reference = Number(row.other ?? 0);
    const delta = reference ? (current - reference) / reference : null;
    const percentagePoints = (current - reference) * 100;
    return {
      id: row.id,
      metric: row.metric,
      current: format(row.kind, current),
      other: format(row.kind, reference),
      delta: delta === null
        ? "—"
        : row.kind === "percent"
          ? `${percentagePoints >= 0 ? "+" : ""}${formatDecimal(percentagePoints, 1, lang)} pp`
          : `${delta >= 0 ? "+" : ""}${formatPercent(delta, 1, lang)}`,
      deltaTone: delta === null || Math.abs(delta) < 0.05 ? "neutral" : delta > 0 ? "harvest" : "sky",
    };
  });
}

function loadImage(source) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Could not render a chart for export."));
    image.src = source;
  });
}

async function exportCharts(nodes, { title, subtitle, filename }) {
  if (document.fonts?.ready) await document.fonts.ready;
  const width = 1400;
  const margin = 40;
  const contentWidth = width - margin * 2;
  const items = [];

  for (const node of nodes) {
    const svg = node.querySelector("svg");
    if (!svg) continue;
    const rect = svg.getBoundingClientRect();
    const ratio = rect.width ? rect.height / rect.width : 0.5;
    const height = Math.max(120, Math.round(contentWidth * ratio));
    const clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(contentWidth));
    clone.setAttribute("height", String(height));
    const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
    style.textContent = "text{fill:#33413a !important;font-family:'Noto Sans Devanagari','Nirmala UI','Segoe UI',sans-serif;}";
    clone.insertBefore(style, clone.firstChild);
    const xml = new XMLSerializer().serializeToString(clone);
    const image = await loadImage(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(xml)}`);
    items.push({ title: node.dataset.chartTitle || "", image, height });
  }
  if (!items.length) return;

  const headerHeight = 120;
  const labelHeight = 34;
  const gap = 22;
  const height = margin + headerHeight
    + items.reduce((sum, item) => sum + labelHeight + item.height + gap, 0)
    + margin;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) return;

  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, width, height);
  context.fillStyle = "#19271f";
  context.font = "700 30px 'Noto Sans Devanagari','Nirmala UI','Segoe UI',sans-serif";
  context.fillText(title, margin, margin + 26);
  context.fillStyle = "#607066";
  context.font = "400 16px 'Noto Sans Devanagari','Nirmala UI','Segoe UI',sans-serif";
  context.fillText(subtitle, margin, margin + 56);

  let y = margin + headerHeight;
  for (const item of items) {
    context.fillStyle = "#19271f";
    context.font = "600 19px 'Noto Sans Devanagari','Nirmala UI','Segoe UI',sans-serif";
    context.fillText(item.title, margin, y + 18);
    y += labelHeight;
    context.drawImage(item.image, margin, y, contentWidth, item.height);
    y += item.height + gap;
    context.strokeStyle = "#e1e3d7";
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(margin, y - gap / 2);
    context.lineTo(width - margin, y - gap / 2);
    context.stroke();
  }

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) throw new Error("The browser could not encode the PNG.");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export default function CorpusAnalysis() {
  const { lang, t, theme } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [search, setSearch] = useState("");
  const [upload, setUpload] = useState(null);
  const [uploadError, setUploadError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [comparison, setComparison] = useState(null);
  const [comparisonError, setComparisonError] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(null);
  const textFileRef = useRef(null);
  const statsFileRef = useRef(null);

  const { data, loading, error, execute } = useRequest(corpusStats, {
    immediate: true,
    initialArgs: [DEFAULT_FILTERS],
  });

  const view = upload?.data ?? data;
  const isUpload = Boolean(upload);
  const busy = loading || uploading;

  const run = (next = filters) => {
    setUpload(null);
    setSearch("");
    execute(next).catch(() => {});
  };

  const update = (patch) => setFilters((current) => ({ ...current, ...patch }));
  const reset = () => {
    setFilters(DEFAULT_FILTERS);
    setSearch("");
    run(DEFAULT_FILTERS);
  };

  const handleTextFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!/\.(txt|md)$/i.test(file.name)) {
      setUploadError(new Error(c.uploadHint));
      return;
    }
    setUploading(true);
    setUploadError(null);
    try {
      const text = await file.text();
      const result = await corpusAnalyze({
        filename: file.name,
        text,
        top_n: filters.top_n,
        ngram: filters.ngram,
        remove_stopwords: filters.remove_stopwords,
      });
      setUpload({ filename: file.name, data: result });
      setSearch("");
    } catch (cause) {
      setUploadError(cause instanceof Error ? cause : new Error(String(cause)));
    } finally {
      setUploading(false);
    }
  };

  const handleStatsFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setComparisonError(null);
    try {
      const parsed = JSON.parse(await file.text());
      if (
        !parsed
        || typeof parsed !== "object"
        || typeof parsed.num_tokens !== "number"
        || typeof parsed.vocab_size !== "number"
      ) {
        throw new Error(c.comparisonError);
      }
      setComparison({ filename: file.name, stats: parsed });
    } catch (cause) {
      setComparisonError(
        cause instanceof Error && cause.message === c.comparisonError
          ? cause
          : new Error(c.comparisonError),
      );
    }
  };

  const handleExport = async () => {
    const nodes = Array.from(document.querySelectorAll("[data-chart-export]"));
    const now = new Date();
    const stamp = now.toISOString().slice(0, 10);
    const dateLabel = now.toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", {
      day: "2-digit",
      month: "long",
      year: "numeric",
    });
    setExporting(true);
    setExportError(null);
    try {
      await exportCharts(nodes, {
        title: c.title,
        subtitle: `${c.exportSubtitle} · ${dateLabel}`,
        filename: `kisan-corpus-charts-${stamp}.png`,
      });
    } catch (cause) {
      setExportError(cause instanceof Error ? cause : new Error(String(cause)));
    } finally {
      setExporting(false);
    }
  };

  const categoryData = useMemo(
    () => (view ? Object.entries(view.category_counts ?? {}).map(([name, value]) => ({ name, value })) : []),
    [view],
  );
  const sourceEntries = useMemo(
    () => (view ? Object.entries(view.source_counts ?? {}) : []),
    [view],
  );
  const sourceOptions = useMemo(
    () => Array.from(new Set([...SOURCES, ...sourceEntries.map(([source]) => source)])),
    [sourceEntries],
  );

  const coverageData = useMemo(
    () => (view?.coverage_curve ?? []).map((point) => ({
      label: `${Math.round(point.target * 100)}%`,
      types: point.types,
      share: Number((point.share * 100).toFixed(1)),
      tokens: point.tokens,
    })),
    [view],
  );
  const sentenceHistogram = useMemo(
    () => (view?.sentence_length_distribution ?? []).map((bin) => ({
      label: `${bin.lower}–${bin.upper ?? "∞"}`,
      count: bin.count,
      share: bin.share,
    })),
    [view],
  );
  const wordHistogram = useMemo(
    () => (view?.word_length_distribution ?? []).map((bin) => ({
      label: `${bin.lower}–${bin.upper ?? "∞"}`,
      count: bin.count,
      share: bin.share,
    })),
    [view],
  );
  const tokenShare = useMemo(() => {
    if (!view) return [];
    const share = view.token_script_share ?? view.script_share;
    return [
      { name: c.devanagari, chartName: c.devanagari, value: share.devanagari, color: colors.palette[0] },
      { name: c.latin, chartName: c.latinShort, value: share.latin, color: colors.palette[1] },
      { name: c.numeric, chartName: c.numeric, value: share.numeric, color: colors.palette[2] },
    ];
  }, [view, c.devanagari, c.latin, c.latinShort, c.numeric, colors.palette]);

  const wordSearch = useMemo(() => {
    const rows = view?.word_frequency?.length
      ? view.word_frequency
      : (view?.top_tokens ?? []).map((item, index) => ({ ...item, rank: index + 1 }));
    const query = search.trim().toLocaleLowerCase();
    const matches = query
      ? rows.filter((row) => row.item.toLocaleLowerCase().includes(query))
      : rows;
    return { rows: matches.slice(0, 50), total: matches.length, all: rows.length };
  }, [view, search]);

  const findings = useMemo(
    () => buildFindings({ view, comparison, lang, isUpload, uploadName: upload?.filename, c }),
    [view, comparison, lang, isUpload, upload?.filename, c],
  );
  const compareRows = useMemo(
    () => comparisonRows(view, comparison, lang, c),
    [view, comparison, lang, c],
  );

  const corpusNote = view?.mock === false
    ? (isUpload ? c.uploadedNote : c.realNote)
    : c.note;
  const sentenceSummary = view?.sentence_length_summary;
  const wordSummary = view?.word_length_summary;
  const sentenceDescription = sentenceSummary
    ? `${c.mean} ${formatNumber(sentenceSummary.mean, lang)} · ${c.median} ${formatNumber(sentenceSummary.median, lang)} · ${c.p90} ${formatNumber(sentenceSummary.p90, lang)}`
    : c.sentenceHistNote;
  const wordDescription = wordSummary
    ? `${c.mean} ${formatNumber(wordSummary.mean, lang)} · ${c.median} ${formatNumber(wordSummary.median, lang)} · ${c.p90} ${formatNumber(wordSummary.p90, lang)}`
    : c.wordHistNote;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={view ? view.mock : true}
        actions={
          <div className="flex flex-wrap gap-2">
            {isUpload && (
              <Button variant="ghost" size="sm" icon={X} onClick={() => setUpload(null)}>
                {c.clearUpload}
              </Button>
            )}
            <Button variant="secondary" size="sm" icon={Download} onClick={handleExport} disabled={exporting || !view}>
              {exporting ? c.exporting : c.exportPng}
            </Button>
            <Button variant="secondary" size="sm" icon={RefreshCw} onClick={() => run()} disabled={busy}>
              {t("common.refresh")}
            </Button>
          </div>
        }
      />

      <Card
        title={c.filters}
        description={corpusNote}
        className="mb-5"
        actions={
          <div className="flex gap-2">
            <Button variant="ghost" size="sm" onClick={reset}>
              {c.reset}
            </Button>
            <Button size="sm" onClick={() => run()} disabled={busy}>
              {busy ? t("common.loading") : c.apply}
            </Button>
          </div>
        }
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
          <Field label={c.category} htmlFor="corpus-category">
            <Select
              id="corpus-category"
              value={filters.category ?? ""}
              onChange={(event) => update({ category: event.target.value || null })}
              options={[
                { value: "", label: c.all },
                ...CATEGORIES.map((category) => ({ value: category, label: category })),
              ]}
            />
          </Field>
          <Field label={c.source} htmlFor="corpus-source">
            <Select
              id="corpus-source"
              value={filters.source ?? ""}
              onChange={(event) => update({ source: event.target.value || null })}
              options={[{ value: "", label: c.all }, ...sourceOptions.map((source) => ({ value: source, label: source }))]}
            />
          </Field>
          <Field label={c.topN} htmlFor="corpus-topn">
            <Select
              id="corpus-topn"
              value={String(filters.top_n)}
              onChange={(event) => update({ top_n: Number(event.target.value) })}
              options={[5, 10, 20, 30].map((value) => ({ value: String(value), label: String(value) }))}
            />
          </Field>
          <Field label={c.ngram}>
            <SegmentedControl
              ariaLabel={c.ngram}
              value={String(filters.ngram)}
              onChange={(value) => update({ ngram: Number(value) })}
              options={[
                { value: "2", label: "bigram" },
                { value: "3", label: "trigram" },
              ]}
            />
          </Field>
          <Toggle
            label={c.removeStopwords}
            description={c.removeHint}
            checked={filters.remove_stopwords}
            onChange={(checked) => update({ remove_stopwords: checked })}
          />
        </div>
      </Card>

      {error && (
        <ErrorBanner error={error} title={c.error} onRetry={() => run()} className="mb-5" />
      )}
      {exportError && (
        <ErrorBanner error={exportError} title={c.exportError} className="mb-5" />
      )}

      <div className="mb-5 grid gap-5 lg:grid-cols-2">
        <Card
          title={c.uploadTitle}
          description={c.uploadDescription}
          actions={upload && (
            <Button variant="ghost" size="sm" icon={X} onClick={() => setUpload(null)}>
              {c.clear}
            </Button>
          )}
        >
          <input
            ref={textFileRef}
            type="file"
            accept=".txt,.md,text/plain,text/markdown"
            className="sr-only"
            onChange={handleTextFile}
          />
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" icon={Upload} onClick={() => textFileRef.current?.click()} disabled={uploading}>
              {uploading ? c.uploading : c.chooseFile}
            </Button>
            <p className="text-xs text-muted">{c.uploadHint}</p>
          </div>
          {upload && (
            <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-ink">
              <Badge tone="brand">{c.uploadedFile}</Badge>
              <span className="break-all">{upload.filename}</span>
            </p>
          )}
          {uploadError && (
            <ErrorBanner compact error={uploadError} title={c.uploadError} className="mt-3" />
          )}
        </Card>

        <Card
          title={c.comparisonTitle}
          description={c.comparisonDescription}
          actions={comparison && (
            <Button variant="ghost" size="sm" icon={X} onClick={() => setComparison(null)}>
              {c.clear}
            </Button>
          )}
        >
          <input
            ref={statsFileRef}
            type="file"
            accept=".json,application/json"
            className="sr-only"
            onChange={handleStatsFile}
          />
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" icon={Upload} onClick={() => statsFileRef.current?.click()}>
              {c.compareFile}
            </Button>
            {comparison && <Badge tone="sky">{comparison.filename}</Badge>}
          </div>
          {comparisonError && (
            <ErrorBanner compact error={comparisonError} title={c.comparisonError} className="mt-3" />
          )}
          {comparison && (
            <div className="mt-4">
              <DataTable
                dense
                caption={c.comparisonTableTitle}
                rows={compareRows}
                columns={[
                  { key: "metric", header: c.metric },
                  { key: "current", header: c.current, align: "right" },
                  { key: "other", header: c.comparison, align: "right" },
                  {
                    key: "delta",
                    header: c.delta,
                    align: "right",
                    render: (row) => <Badge tone={row.deltaTone}>{row.delta}</Badge>,
                  },
                ]}
              />
            </div>
          )}
        </Card>
      </div>

      {loading && !view ? (
        <PageLoader label={c.loading} />
      ) : view ? (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatTile
              label={c.tokens}
              value={formatNumber(view.num_tokens, lang)}
              hint={`${formatNumber(view.num_docs, lang)} ${c.docs}`}
              icon={CaseSensitive}
            />
            <StatTile
              label={c.vocab}
              value={formatNumber(view.vocab_size, lang)}
              hint={`${formatNumber(view.hapax_count, lang)} ${c.hapax}`}
              icon={BookOpen}
              tone="earth"
            />
            <StatTile
              label={c.ttr}
              value={formatDecimal(view.type_token_ratio, 3, lang)}
              hint={`${formatPercent(view.vocab_size ? view.hapax_count / view.vocab_size : 0, 1, lang)} ${c.hapax}`}
              icon={Fingerprint}
              tone="harvest"
            />
            <StatTile
              label={c.sentences}
              value={formatNumber(view.num_sentences, lang)}
              hint={`${formatNumber(view.avg_doc_len_tokens, lang)} ${c.avgDoc}`}
              icon={Files}
              tone="sky"
            />
            <StatTile
              label={c.avgSentence}
              value={formatNumber(view.avg_sentence_len_tokens, lang)}
              hint={sentenceSummary
                ? `${c.median} ${formatNumber(sentenceSummary.median, lang)} · ${c.p90} ${formatNumber(sentenceSummary.p90, lang)}`
                : c.avgSentence}
              icon={AlignLeft}
              tone="violet"
            />
          </div>

          <Card
            title={c.observations}
            description={c.observationsNote}
            actions={view.generated_at ? (
              <Badge tone="neutral">
                {c.generatedAt} · {new Date(view.generated_at).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN")}
              </Badge>
            ) : null}
          >
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {findings.map((finding) => {
                const tone = OBS_TONES[finding.tone] ?? OBS_TONES.neutral;
                return (
                  <div key={`${finding.title}-${finding.body}`} className={cn("rounded-xl border px-4 py-3", tone.className)}>
                    <div className={cn("flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.12em]", tone.iconClass)}>
                      <tone.Icon size={15} />
                      {finding.title}
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-ink">{finding.body}</p>
                  </div>
                );
              })}
            </div>
          </Card>

          <div className="grid gap-5 lg:grid-cols-3">
            <ChartCard
              title={c.zipf}
              description={c.zipfNote}
              className="lg:col-span-2"
              action={<Badge tone="neutral">log-log</Badge>}
            >
              <div data-chart-export data-chart-title={c.zipf} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={view.zipf ?? []} margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
                    <CartesianGrid stroke={colors.grid} />
                    <XAxis
                      dataKey="rank"
                      type="number"
                      scale="log"
                      domain={[1, "auto"]}
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      tickFormatter={(value) => formatNumber(value, lang)}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "शब्द की रैंक (लॉग स्केल)", "Word rank (log scale)"), colors)}
                    />
                    <YAxis
                      type="number"
                      scale="log"
                      domain={[1, "auto"]}
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      tickFormatter={(value) => formatNumber(value, lang)}
                      width={64}
                      label={yTitle(pick(lang, "आवृत्ति (लॉग स्केल)", "Frequency (log scale)"), colors)}
                    />
                    <Tooltip content={<ChartTooltip valueFormatter={(value) => formatNumber(value, lang)} />} />
                    <Line
                      isAnimationActive={false}
                      type="monotone"
                      dataKey="freq"
                      name={c.count}
                      stroke={colors.palette[1]}
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <Card title={c.tokenShare} description={c.tokenShareNote}>
              <div data-chart-export data-chart-title={c.tokenShare} style={{ height: 220 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      isAnimationActive={false}
                      data={tokenShare}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={58}
                      outerRadius={88}
                      paddingAngle={3}
                    >
                      {tokenShare.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip valueFormatter={(value) => formatPercent(value, 1, lang)} />} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 space-y-3">
                <ShareBar label={c.devanagari} value={tokenShare[0]?.value ?? 0} color={colors.palette[0]} lang={lang} />
                <ShareBar label={c.latin} value={tokenShare[1]?.value ?? 0} color={colors.palette[1]} lang={lang} />
                <ShareBar label={c.numeric} value={tokenShare[2]?.value ?? 0} color={colors.palette[2]} lang={lang} />
              </div>
            </Card>
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <ChartCard title={c.coverage} description={c.coverageNote}>
              <div data-chart-export data-chart-title={c.coverage} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={coverageData} margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
                    <CartesianGrid vertical={false} stroke={colors.grid} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "लक्ष्य टोकन कवरेज", "Target token coverage"), colors)}
                    />
                    <YAxis
                      yAxisId="types"
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      width={64}
                      label={yTitle(pick(lang, "आवश्यक शब्द-प्रकार", "Word types needed"), colors)}
                    />
                    <YAxis
                      yAxisId="share"
                      orientation="right"
                      domain={[0, 100]}
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      tickFormatter={(value) => `${value}%`}
                      width={56}
                      label={yTitle(pick(lang, "कवर हुए टोकन (%)", "Tokens covered (%)"), colors, "right")}
                    />
                    <Tooltip
                      content={(
                        <ChartTooltip
                          valueFormatter={(value, item) => (
                            item?.dataKey === "share" ? `${value}%` : formatNumber(value, lang)
                          )}
                        />
                      )}
                    />
                    <Legend />
                    <Bar
                      yAxisId="types"
                      isAnimationActive={false}
                      dataKey="types"
                      name={c.coverageTypes}
                      fill={colors.palette[3]}
                      radius={[6, 6, 0, 0]}
                    />
                    <Line
                      yAxisId="share"
                      isAnimationActive={false}
                      type="monotone"
                      dataKey="share"
                      name={c.coverageShare}
                      stroke={colors.palette[1]}
                      strokeWidth={2}
                      dot={{ r: 4 }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title={c.sentenceHist} description={sentenceDescription}>
              <div data-chart-export data-chart-title={c.sentenceHist} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={sentenceHistogram} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
                    <CartesianGrid vertical={false} stroke={colors.grid} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 10 }}
                      stroke={colors.axis}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "वाक्य लंबाई (टोकन)", "Sentence length (tokens)"), colors)}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      allowDecimals={false}
                      label={yTitle(pick(lang, "वाक्यों की संख्या", "Number of sentences"), colors)}
                    />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: colors.cursor }} />
                    <Bar isAnimationActive={false} dataKey="count" name={c.sentences} fill={colors.palette[0]} radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title={c.wordHist} description={wordDescription}>
              <div data-chart-export data-chart-title={c.wordHist} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={wordHistogram} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
                    <CartesianGrid vertical={false} stroke={colors.grid} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 10 }}
                      stroke={colors.axis}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "शब्द लंबाई (अक्षर)", "Word length (characters)"), colors)}
                    />
                    <YAxis
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      allowDecimals={false}
                      label={yTitle(pick(lang, "टोकन की संख्या", "Number of tokens"), colors)}
                    />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: colors.cursor }} />
                    <Bar isAnimationActive={false} dataKey="count" name={c.tokens} fill={colors.palette[2]} radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <ChartCard title={c.topTokens} description={c.topTokensNote}>
              <div data-chart-export data-chart-title={c.topTokens} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={view.top_tokens ?? []} layout="vertical" margin={{ top: 4, right: 20, bottom: 0, left: 12 }}>
                    <CartesianGrid horizontal={false} stroke={colors.grid} />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      allowDecimals={false}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "आवृत्ति (बार)", "Frequency (count)"), colors)}
                    />
                    <YAxis
                      type="category"
                      dataKey="item"
                      width={105}
                      tick={{ fontSize: 12 }}
                      stroke={colors.axis}
                      label={yTitle(pick(lang, "टोकन", "Token"), colors)}
                    />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: colors.cursor }} />
                    <Bar isAnimationActive={false} dataKey="count" name={c.count} fill={colors.palette[0]} radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title={`${c.topNgrams} · ${view.ngram}-gram`}>
              <div data-chart-export data-chart-title={`${c.topNgrams} · ${view.ngram}-gram`} className="h-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={view.top_ngrams ?? []} layout="vertical" margin={{ top: 4, right: 20, bottom: 0, left: 12 }}>
                    <CartesianGrid horizontal={false} stroke={colors.grid} />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      allowDecimals={false}
                      height={X_TITLE_HEIGHT}
                      label={xTitle(pick(lang, "आवृत्ति (बार)", "Frequency (count)"), colors)}
                    />
                    <YAxis
                      type="category"
                      dataKey="item"
                      width={145}
                      tick={{ fontSize: 11 }}
                      stroke={colors.axis}
                      label={yTitle(`${view.ngram}-gram`, colors)}
                    />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: colors.cursor }} />
                    <Bar isAnimationActive={false} dataKey="count" name={c.count} fill={colors.palette[2]} radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <Card title={c.units} description={c.unitsNote}>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted">{c.units}</p>
                  <MiniFreqList items={view.top_units ?? []} color={colors.palette[3]} empty="—" />
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted">{c.chemicals}</p>
                  <MiniFreqList items={view.top_chemicals ?? []} color={colors.palette[2]} empty="—" />
                </div>
              </div>
            </Card>

            <Card title={c.codeMixed}>
              {view.code_mixed_examples?.length ? (
                <ul className="space-y-2.5">
                  {view.code_mixed_examples.map((example) => (
                    <li key={example} className="rounded-xl border border-line bg-surface-2/40 px-3 py-2 text-sm leading-relaxed text-ink">
                      {example}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">{c.noCodeMixed}</p>
              )}
            </Card>

            <Card title={`${c.categories} · ${c.sources}`}>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted">{c.categories}</p>
                  <CountList entries={categoryData.map((item) => [item.name, item.value])} color={colors.palette[0]} empty="—" />
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted">{c.sources}</p>
                  <CountList entries={sourceEntries} color={colors.palette[1]} empty="—" />
                </div>
              </div>
            </Card>
          </div>

          <Card
            title={c.vocabulary}
            description={`${c.vocabularyNote} ${c.showing} ${wordSearch.rows.length} / ${wordSearch.total}${wordSearch.total !== wordSearch.all ? ` (${wordSearch.all})` : ""}.`}
            actions={
              <div className="relative">
                <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                <TextInput
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder={c.searchPlaceholder}
                  className="w-56 pl-9"
                  aria-label={c.searchPlaceholder}
                />
              </div>
            }
          >
            <DataTable
              caption={c.vocabulary}
              rows={wordSearch.rows}
              columns={[
                { key: "rank", header: c.rank, className: "w-16", align: "right" },
                { key: "item", header: c.token, render: (row) => <span className="font-medium">{row.item}</span> },
                { key: "count", header: c.count, align: "right" },
              ]}
              emptyTitle={c.noMatches}
              emptyDescription={search ? `${c.searchPlaceholder} “${search}”` : undefined}
              dense
            />
          </Card>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}
    </>
  );
}
