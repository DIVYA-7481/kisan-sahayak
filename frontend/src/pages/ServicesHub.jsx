import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  ExternalLink,
  FileText,
  Landmark,
  MessageSquare,
  Minus,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { mandiOptions, mandiPrice, schemesSearch, summarizeText } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme, pick, X_TITLE_HEIGHT, xTitle, yTitle } from "../lib/chartTheme.js";
import {
  formatCurrency,
  formatDate,
  formatDecimal,
  formatNumber,
  formatPercent,
} from "../lib/format.js";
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
import EmptyState from "../components/EmptyState.jsx";
import SourceBadge from "../components/SourceBadge.jsx";
import { Field, SegmentedControl, Select, Textarea, TextInput } from "../components/controls.jsx";
import ChartTooltip from "../components/ChartTooltip.jsx";

const PAGE = getPage("services");

const COPY = {
  hi: {
    title: "मंडी · योजनाएं · सारांश",
    subtitle: "तीन कृषि सेवाएँ एक ही पेज पर: मंडी भाव का रुझान, सरकारी योजनाओं की खोज और हिन्दी पाठ का सारांश।",
    tabs: {
      mandi: { label: "मंडी भाव", desc: "फसल के दाम और रुझान" },
      schemes: { label: "योजनाएं", desc: "पात्रता और आवेदन" },
      summarize: { label: "सारांश", desc: "लंबे पाठ को छोटा करें" },
    },
    mandi: {
      formTitle: "मंडी भाव देखें",
      formDesc: "data.gov.in (Agmarknet) से भाव। API कुंजी न हो या कॉल विफल हो तो सहेजा हुआ या नमूना CSV डेटा दिखता है।",
      crop: "फसल",
      market: "मंडी (वैकल्पिक)",
      marketPlaceholder: "जैसे: Karnal",
      state: "राज्य",
      allStates: "सभी राज्य",
      district: "ज़िला (वैकल्पिक)",
      districtPlaceholder: "अंग्रेज़ी वर्तनी, जैसे: Karnal",
      days: "दिन",
      markets: "शामिल मंडियाँ",
      askChat: "चैटबॉट से पूछें",
      modes: {
        live: "लाइव (data.gov.in)",
        cache: "सहेजा हुआ डेटा",
        sample: "नमूना डेटा",
        mock: "mock डेटा",
      },
      modeNotes: {
        live: "ये आज के ताज़ा भाव हैं। रुझान तभी दिखता है जब कई दिनों के भाव सहेजे जा चुके हों।",
        cache: "ये पहले सहेजे गए लाइव भाव हैं; आज का भाव अलग हो सकता है।",
        sample: "ये उदाहरण के लिए बनाए गए भाव हैं, असली मंडी भाव नहीं। असली भाव के लिए .env में DATA_GOV_API_KEY डालें।",
        mock: "ये mock भाव हैं, केवल UI प्रदर्शन के लिए।",
      },
      noteLabel: "विवरण",
      run: "भाव देखें",
      modal: "मॉडल भाव",
      min: "न्यूनतम",
      max: "अधिकतम",
      change: "बदलाव",
      chart: "मूल्य रुझान",
      chartDesc: "मॉडल भाव मुख्य रेखा; न्यूनतम और अधिकतम धराशायी रेखाएँ।",
      advisory: "कृषि सलाह",
      advisoryHindi: "सलाह हिन्दी में उपलब्ध है।",
      source: "स्रोत",
      unit: "इकाई",
      latest: "अंतिम अपडेट",
      trendUp: "बढ़ रहा है",
      trendDown: "घट रहा है",
      trendStable: "स्थिर है",
      loading: "मंडी भाव लोड हो रहे हैं…",
      error: "मंडी भाव नहीं मिले",
    },
    schemes: {
      formTitle: "योजना खोजें",
      formDesc: "कीवर्ड और श्रेणी से सरकारी योजनाएँ खोजें; पात्रता, दस्तावेज़ और आवेदन विधि देखें।",
      query: "क्या खोज रहे हैं?",
      queryPlaceholder: "जैसे: फसल बीमा, किसान सम्मान निधि",
      category: "श्रेणी",
      all: "सभी",
      topK: "परिणाम",
      run: "योजनाएँ खोजें",
      results: "मिली योजनाएँ",
      resultsDesc: "TF-IDF रिट्रीवर के स्कोर के अनुसार क्रमबद्ध।",
      askChat: "चैटबॉट से पूछें",
      askChatText: "के लिए कौन से दस्तावेज़ चाहिए?",
      benefit: "लाभ",
      eligibility: "पात्रता",
      documents: "आवश्यक दस्तावेज़",
      apply: "आवेदन कैसे करें",
      ministry: "मंत्रालय",
      score: "मेल स्कोर",
      noResults: "कोई योजना नहीं मिली",
      noResultsDesc: "कीवर्ड बदलें (जैसे: फसल बीमा, किसान क्रेडिट कार्ड, सोलर पंप) या श्रेणी हटाएँ।",
      loading: "योजनाएँ खोजी जा रही हैं…",
      error: "योजना परिणाम नहीं मिले",
      note: "यह जानकारी सामान्य सारांश है; राशि और शर्तें बदलती रहती हैं। आवेदन से पहले आधिकारिक पोर्टल या अपने KVK पर पुष्टि करें।",
      noLink: "इस योजना का एक अलग आधिकारिक पेज नहीं जोड़ा गया है; बैंक या कृषि कार्यालय से पूछें।",
      categories: {
        income_support: "आय सहायता",
        insurance: "बीमा",
        credit: "ऋण",
        energy: "ऊर्जा",
        soil: "मृदा",
        irrigation: "सिंचाई",
        machinery: "कृषि यंत्र",
        organic: "जैविक खेती",
        pension: "पेंशन",
      },
    },
    summarize: {
      formTitle: "पाठ का सारांश",
      formDesc: "हिन्दी कृषि पाठ चिपकाएँ। TextRank वाक्यों का ग्राफ बनाकर सबसे केंद्रीय वाक्य चुनता है; नया वाक्य कभी नहीं लिखता।",
      text: "पाठ",
      sample: "नमूना पाठ",
      maxSentences: "वाक्य",
      method: "विधि",
      extractive: "TextRank (TF-IDF)",
      embedding: "TextRank (transformer)",
      methodHint: "transformer विधि के लिए रिट्रीवल इंडेक्स बना होना चाहिए।",
      lengths: "मूल पाठ बनाम सारांश की लंबाई",
      lengthsDesc: "शब्दों और अक्षरों में तुलना।",
      original: "मूल पाठ",
      summaryShort: "सारांश",
      words: "शब्द",
      chars: "अक्षर",
      shorter: "छोटा",
      fromChat: "यह पाठ चैटबॉट के उत्तर से आया है।",
      run: "सारांश बनाएँ",
      summary: "सारांश",
      summaryDesc: "चुने गए वाक्य मूल क्रम में दिखाए गए हैं।",
      sentencesIn: "इनपुट वाक्य",
      sentencesOut: "सारांश वाक्य",
      compression: "संपीड़न अनुपात",
      sentenceTable: "वाक्य-स्तरीय स्कोर",
      sentenceTableDesc: "हर वाक्य का सामान्यीकृत स्कोर और चयन स्थिति।",
      index: "#",
      sentence: "वाक्य",
      score: "स्कोर",
      selected: "चुना गया",
      notSelected: "छोड़ा गया",
      note: "Extractive सारांश मूल वाक्य ही दोहराता है, इसलिए उसमें गलत तथ्य जुड़ने का जोखिम नहीं; पर वह वाक्य सरल भी नहीं करता।",
      loading: "सारांश बन रहा है…",
      error: "सारांश नहीं बन सका",
      methodLabel: "विधि",
    },
    refresh: "रिफ़्रेश",
  },
  en: {
    title: "Mandi · Schemes · Summarizer",
    subtitle: "Three agriculture services on one page: mandi price trends, government scheme search and Hindi text summarisation.",
    tabs: {
      mandi: { label: "Mandi prices", desc: "Crop prices and trend" },
      schemes: { label: "Schemes", desc: "Eligibility and application" },
      summarize: { label: "Summarizer", desc: "Shorten a long passage" },
    },
    mandi: {
      formTitle: "Check mandi prices",
      formDesc: "Prices from data.gov.in (Agmarknet). Without an API key, or if the call fails, saved or sample CSV data is shown.",
      crop: "Crop",
      market: "Market (optional)",
      marketPlaceholder: "e.g. Karnal",
      state: "State",
      allStates: "All states",
      district: "District (optional)",
      districtPlaceholder: "English spelling, e.g. Karnal",
      days: "Days",
      markets: "Markets included",
      askChat: "Ask the chatbot",
      modes: {
        live: "Live (data.gov.in)",
        cache: "Saved data",
        sample: "Sample data",
        mock: "Mock data",
      },
      modeNotes: {
        live: "These are today's prices. A trend appears only once several days of prices have been saved.",
        cache: "These are live prices saved earlier; today's price may differ.",
        sample: "These are illustrative numbers, not real mandi prices. Set DATA_GOV_API_KEY in .env for real prices.",
        mock: "These are mock prices for UI demonstration only.",
      },
      noteLabel: "Detail",
      run: "Show prices",
      modal: "Modal price",
      min: "Minimum",
      max: "Maximum",
      change: "Change",
      chart: "Price trend",
      chartDesc: "The modal price is the main line; minimum and maximum are dashed.",
      advisory: "Advisory",
      advisoryHindi: "The advisory is available in Hindi.",
      source: "Source",
      unit: "Unit",
      latest: "Last updated",
      trendUp: "Rising",
      trendDown: "Falling",
      trendStable: "Stable",
      loading: "Loading mandi prices…",
      error: "Could not load mandi prices",
    },
    schemes: {
      formTitle: "Search schemes",
      formDesc: "Find government schemes by keyword and category; inspect eligibility, documents and how to apply.",
      query: "What are you looking for?",
      queryPlaceholder: "e.g. crop insurance, farmer income support",
      category: "Category",
      all: "All",
      topK: "Results",
      run: "Search schemes",
      results: "Matching schemes",
      resultsDesc: "Ordered by the TF-IDF retriever's score.",
      askChat: "Ask the chatbot",
      askChatText: "के लिए कौन से दस्तावेज़ चाहिए?", // the chatbot is Hindi-only, so the question stays Hindi
      benefit: "Benefit",
      eligibility: "Eligibility",
      documents: "Documents required",
      apply: "How to apply",
      ministry: "Ministry",
      score: "Match score",
      noResults: "No schemes found",
      noResultsDesc: "Change the keyword (e.g. crop insurance, Kisan Credit Card, solar pump) or clear the category.",
      loading: "Searching schemes…",
      error: "Could not load schemes",
      note: "This is a general summary; amounts and conditions change. Confirm on the official portal or at your KVK before applying.",
      noLink: "No separate official page has been added for this scheme; ask your bank or agriculture office.",
      categories: {
        income_support: "Income support",
        insurance: "Insurance",
        credit: "Credit",
        energy: "Energy",
        soil: "Soil",
        irrigation: "Irrigation",
        machinery: "Farm machinery",
        organic: "Organic farming",
        pension: "Pension",
      },
    },
    summarize: {
      formTitle: "Summarise a passage",
      formDesc: "Paste a Hindi agriculture passage. TextRank builds a sentence graph and keeps the most central sentences; it never writes new ones.",
      text: "Passage",
      sample: "Load sample",
      maxSentences: "Sentences",
      method: "Method",
      extractive: "TextRank (TF-IDF)",
      embedding: "TextRank (transformer)",
      methodHint: "The transformer method needs the retrieval index to be built.",
      lengths: "Original vs summary length",
      lengthsDesc: "Compared in words and characters.",
      original: "Original",
      summaryShort: "Summary",
      words: "words",
      chars: "characters",
      shorter: "shorter",
      fromChat: "This text came from a chatbot answer.",
      run: "Create summary",
      summary: "Summary",
      summaryDesc: "Selected sentences appear in their original order.",
      sentencesIn: "Input sentences",
      sentencesOut: "Summary sentences",
      compression: "Compression ratio",
      sentenceTable: "Sentence scores",
      sentenceTableDesc: "Normalised score and selection status for every sentence.",
      index: "#",
      sentence: "Sentence",
      score: "Score",
      selected: "Selected",
      notSelected: "Skipped",
      note: "An extractive summary repeats original sentences, so it cannot add false facts; it also does not simplify them.",
      loading: "Creating summary…",
      error: "Could not summarise",
      methodLabel: "Method",
    },
    refresh: "Refresh",
  },
};

const TABS = [
  { value: "mandi", icon: TrendingUp },
  { value: "schemes", icon: Landmark },
  { value: "summarize", icon: FileText },
];

// Used until /mandi/options answers (and if it never does), so the form is usable immediately.
const FALLBACK_CROPS = [
  { hi: "गेहूं", en: "wheat" },
  { hi: "धान", en: "paddy" },
  { hi: "मक्का", en: "maize" },
  { hi: "चना", en: "chickpea" },
  { hi: "सरसों", en: "mustard" },
  { hi: "कपास", en: "cotton" },
  { hi: "टमाटर", en: "tomato" },
  { hi: "आलू", en: "potato" },
  { hi: "प्याज", en: "onion" },
];

const MODE_TONES = { live: "brand", cache: "sky", sample: "harvest", mock: "neutral" };

const SCHEME_TONES = {
  income_support: "brand",
  insurance: "sky",
  credit: "harvest",
  energy: "violet",
  soil: "earth",
  irrigation: "brand",
  machinery: "earth",
  organic: "brand",
  pension: "violet",
};

const SAMPLE_SUMMARY =
  "गेहूं की फसल में पीला रतुआ रोग पत्तियों पर पीले रंग की धारियों के रूप में दिखाई देता है। " +
  "रोग बढ़ने पर पत्तियाँ सूख जाती हैं और उत्पादन कम हो जाता है। " +
  "किसान भाई समय पर फसल की जाँच करें और कृषि विशेषज्ञ की सलाह से उपयुक्त फफूंदनाशक का छिड़काव करें। " +
  "छिड़काव करते समय मास्क और दस्ताने पहनें तथा बच्चों और पशुओं को खेत से दूर रखें।";

const INITIAL_MANDI = { crop: "गेहूं", market: "", state: "", district: "", days: 7 };

export default function ServicesHub() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  // The tab lives in the URL so the chatbot's follow-up chips can deep-link to it (/services?tab=mandi).
  const tab = TABS.some((item) => item.value === searchParams.get("tab")) ? searchParams.get("tab") : "mandi";
  const setTab = (value) => setSearchParams({ tab: value }, { replace: true });

  const [mandiForm, setMandiForm] = useState(INITIAL_MANDI);
  const [schemeQuery, setSchemeQuery] = useState("फसल बीमा");
  const [schemeCategory, setSchemeCategory] = useState("");
  const [schemeTopK, setSchemeTopK] = useState(3);
  const [summaryText, setSummaryText] = useState(SAMPLE_SUMMARY);
  const [maxSentences, setMaxSentences] = useState(2);
  const [summaryMethod, setSummaryMethod] = useState("extractive");
  const [textFromChat, setTextFromChat] = useState(false);
  const handoffDone = useRef(false);

  const options = useRequest(mandiOptions, { immediate: true });
  const crops = options.data?.crops ?? FALLBACK_CROPS;
  const states = options.data?.states ?? [];

  const mandi = useRequest(mandiPrice, {
    immediate: true,
    initialArgs: [{ crop: INITIAL_MANDI.crop, market: null, state: null, district: null, days: INITIAL_MANDI.days }],
  });
  const schemes = useRequest(schemesSearch, {
    immediate: true,
    initialArgs: [{ query: "फसल बीमा", category: null, top_k: 3 }],
  });
  const summary = useRequest(summarizeText, {
    immediate: true,
    initialArgs: [{ text: SAMPLE_SUMMARY, max_sentences: 2, method: "extractive" }],
  });

  const runMandi = (event, form = mandiForm) => {
    event?.preventDefault();
    mandi
      .execute({
        crop: form.crop,
        market: form.market.trim() || null,
        state: form.state || null,
        district: form.district.trim() || null,
        days: form.days,
      })
      .catch(() => {});
  };

  const runSchemes = (event) => {
    event?.preventDefault();
    if (!schemeQuery.trim()) return;
    schemes
      .execute({
        query: schemeQuery,
        category: schemeCategory || null,
        top_k: schemeTopK,
      })
      .catch(() => {});
  };

  const runSummary = (event) => {
    event?.preventDefault();
    if (!summaryText.trim()) return;
    summary
      .execute({
        text: summaryText,
        max_sentences: maxSentences,
        method: summaryMethod,
      })
      .catch(() => {});
  };

  // The chatbot's follow-up chips arrive here with router state: { crop, state } | { query } | { text }.
  useEffect(() => {
    const handoff = location.state;
    if (!handoff || handoffDone.current) return;
    handoffDone.current = true;
    if (handoff.crop) {
      const form = { ...INITIAL_MANDI, crop: handoff.crop, state: handoff.state ?? "" };
      setMandiForm(form);
      runMandi(undefined, form);
    }
    if (handoff.query) {
      setSchemeQuery(handoff.query);
      schemes.execute({ query: handoff.query, category: null, top_k: schemeTopK }).catch(() => {});
    }
    if (handoff.text) {
      setSummaryText(handoff.text);
      setTextFromChat(true);
      summary.execute({ text: handoff.text, max_sentences: 3, method: "extractive" }).catch(() => {});
      setMaxSentences(3);
    }
    navigate(`${location.pathname}${location.search}`, { replace: true, state: null });
    // runMandi/schemes/summary are re-created every render; the ref above makes this a once-only effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location]);

  const askChat = (text) => navigate("/chat", { state: { ask: text } });

  const refresh = () => {
    if (tab === "mandi") runMandi();
    else if (tab === "schemes") runSchemes();
    else runSummary();
  };

  const shortDate = (value) => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", {
      day: "2-digit",
      month: "short",
    }).format(date);
  };

  const mandiData = mandi.data;
  const schemeData = schemes.data;
  const summaryData = summary.data;
  const mandiSeries = mandiData
    ? mandiData.series.map((point) => ({ ...point, label: shortDate(point.date) }))
    : [];
  const trendMeta = mandiData
    ? {
        up: { label: c.mandi.trendUp, tone: "brand", icon: ArrowUpRight },
        down: { label: c.mandi.trendDown, tone: "red", icon: ArrowDownRight },
        stable: { label: c.mandi.trendStable, tone: "neutral", icon: Minus },
      }[mandiData.trend]
    : null;
  const TrendIcon = trendMeta?.icon ?? Minus;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={[mandi.data, schemes.data, summary.data].some((d) => d?.mock)}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={refresh} disabled={mandi.loading || schemes.loading || summary.loading}>
            {c.refresh}
          </Button>
        }
      />

      <div className="mb-5 grid gap-2 sm:grid-cols-3">
        {TABS.map((item) => {
          const Icon = item.icon;
          const active = tab === item.value;
          return (
            <button
              key={item.value}
              type="button"
              onClick={() => setTab(item.value)}
              aria-pressed={active}
              className={cn(
                "flex items-start gap-3 rounded-2xl border p-3.5 text-left transition",
                active
                  ? "border-brand-300 bg-brand-50/80 shadow-soft dark:border-brand-700 dark:bg-brand-950/40"
                  : "border-line bg-surface hover:border-brand-200 hover:bg-surface-2/50",
              )}
            >
              <span
                className={cn(
                  "grid h-9 w-9 shrink-0 place-items-center rounded-xl",
                  active
                    ? "bg-brand-600 text-white"
                    : "bg-surface-2 text-muted",
                )}
              >
                <Icon size={17} />
              </span>
              <span className="min-w-0">
                <span className={cn("block text-sm font-semibold", active ? "text-brand-900 dark:text-brand-100" : "text-ink")}>
                  {c.tabs[item.value].label}
                </span>
                <span className="mt-0.5 block text-[11px] text-muted">{c.tabs[item.value].desc}</span>
              </span>
            </button>
          );
        })}
      </div>

      {tab === "mandi" && (
        <div className="space-y-5">
          <Card title={c.mandi.formTitle} description={c.mandi.formDesc}>
            <form onSubmit={runMandi} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[1fr_1fr_1fr_1fr_auto_auto] xl:items-end">
                <Field label={c.mandi.crop} htmlFor="mandi-crop">
                  <Select
                    id="mandi-crop"
                    value={mandiForm.crop}
                    onChange={(event) => setMandiForm((current) => ({ ...current, crop: event.target.value }))}
                    options={crops.map((crop) => ({
                      value: crop.hi,
                      label: lang === "hi" ? crop.hi : `${crop.en} · ${crop.hi}`,
                    }))}
                  />
                </Field>
                <Field label={c.mandi.state} htmlFor="mandi-state">
                  <Select
                    id="mandi-state"
                    value={mandiForm.state}
                    onChange={(event) => setMandiForm((current) => ({ ...current, state: event.target.value }))}
                    options={[
                      { value: "", label: c.mandi.allStates },
                      ...states.map((state) => ({
                        value: state.hi,
                        label: lang === "hi" ? state.hi : `${state.en} · ${state.hi}`,
                      })),
                    ]}
                  />
                </Field>
                <Field label={c.mandi.district} htmlFor="mandi-district">
                  <TextInput
                    id="mandi-district"
                    value={mandiForm.district}
                    onChange={(event) => setMandiForm((current) => ({ ...current, district: event.target.value }))}
                    placeholder={c.mandi.districtPlaceholder}
                  />
                </Field>
                <Field label={c.mandi.market} htmlFor="mandi-market">
                  <TextInput
                    id="mandi-market"
                    value={mandiForm.market}
                    onChange={(event) => setMandiForm((current) => ({ ...current, market: event.target.value }))}
                    placeholder={c.mandi.marketPlaceholder}
                  />
                </Field>
                <Field label={c.mandi.days} htmlFor="mandi-days">
                  <Select
                    id="mandi-days"
                    value={String(mandiForm.days)}
                    onChange={(event) => setMandiForm((current) => ({ ...current, days: Number(event.target.value) }))}
                    options={[7, 14, 30, 90].map((value) => ({ value: String(value), label: String(value) }))}
                  />
                </Field>
                <Button type="submit" icon={TrendingUp} disabled={mandi.loading}>
                  {mandi.loading ? t("common.loading") : c.mandi.run}
                </Button>
              </div>
            </form>
          </Card>

          {mandi.error && (
            <ErrorBanner error={mandi.error} title={c.mandi.error} onRetry={() => runMandi()} />
          )}

          {mandi.loading && !mandiData ? (
            <PageLoader label={c.mandi.loading} />
          ) : mandiData ? (
            <>
              <div
                className={cn(
                  "flex flex-wrap items-start gap-3 rounded-xl border px-4 py-3 text-sm",
                  mandiData.data_mode === "live"
                    ? "border-brand-200 bg-brand-50/60 dark:border-brand-800/60 dark:bg-brand-950/30"
                    : "border-harvest-200 bg-harvest-50/70 dark:border-harvest-800/60 dark:bg-harvest-950/30",
                )}
              >
                <Badge tone={MODE_TONES[mandiData.data_mode] ?? "neutral"} dot>
                  {c.mandi.modes[mandiData.data_mode] ?? mandiData.data_mode}
                </Badge>
                <p className="min-w-0 flex-1 text-ink">
                  {c.mandi.modeNotes[mandiData.data_mode]}
                  {mandiData.note && (
                    <span className="mt-1 block text-xs text-muted">
                      {c.mandi.noteLabel}: {mandiData.note}
                    </span>
                  )}
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <StatTile
                  label={c.mandi.modal}
                  value={formatCurrency(mandiData.latest.modal_price, lang)}
                  hint={`${mandiData.unit} · ${formatDate(mandiData.latest.date, lang)}`}
                  icon={TrendingUp}
                />
                <StatTile
                  label={c.mandi.min}
                  value={formatCurrency(mandiData.latest.min_price, lang)}
                  hint={mandiData.market}
                  icon={ArrowDownRight}
                  tone="earth"
                />
                <StatTile
                  label={c.mandi.max}
                  value={formatCurrency(mandiData.latest.max_price, lang)}
                  hint={mandiData.state}
                  icon={ArrowUpRight}
                  tone="harvest"
                />
                <StatTile
                  label={c.mandi.change}
                  value={`${mandiData.change_pct > 0 ? "+" : ""}${formatDecimal(mandiData.change_pct, 2, lang)}%`}
                  hint={trendMeta?.label}
                  icon={TrendIcon}
                  tone={mandiData.trend === "down" ? "earth" : "sky"}
                />
              </div>

              <div className="grid gap-5 lg:grid-cols-[1.5fr_1fr]">
                <ChartCard title={c.mandi.chart} description={c.mandi.chartDesc}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={mandiSeries} margin={{ top: 8, right: 16, bottom: 4, left: 8 }}>
                      <CartesianGrid stroke={colors.grid} />
                      <XAxis
                        dataKey="label"
                        tick={{ fontSize: 11 }}
                        stroke={colors.axis}
                        height={X_TITLE_HEIGHT}
                        label={xTitle(pick(lang, "आवक की तारीख", "Arrival date"), colors)}
                      />
                      <YAxis
                        tick={{ fontSize: 11 }}
                        stroke={colors.axis}
                        tickFormatter={(value) => formatNumber(value, lang)}
                        width={72}
                        label={yTitle(pick(lang, "भाव (₹ प्रति क्विंटल)", "Price (₹ per quintal)"), colors)}
                      />
                      <Tooltip
                        content={<ChartTooltip valueFormatter={(value) => formatCurrency(value, lang)} />}
                      />
                      <Legend />
                      <Line
                        type="monotone"
                        dataKey="modal_price"
                        name={c.mandi.modal}
                        stroke={colors.palette[0]}
                        strokeWidth={2.4}
                        dot={mandiSeries.length < 3}
                        isAnimationActive={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="min_price"
                        name={c.mandi.min}
                        stroke={colors.palette[2]}
                        strokeWidth={1.5}
                        strokeDasharray="5 4"
                        dot={false}
                        isAnimationActive={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="max_price"
                        name={c.mandi.max}
                        stroke={colors.palette[1]}
                        strokeWidth={1.5}
                        strokeDasharray="5 4"
                        dot={false}
                        isAnimationActive={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </ChartCard>

                <Card title={c.mandi.advisory}>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={trendMeta?.tone ?? "neutral"}>
                      <TrendIcon size={11} />
                      {trendMeta?.label}
                    </Badge>
                    <Badge tone="neutral">{mandiData.crop_hi}</Badge>
                    <Badge tone="neutral">{mandiData.market}</Badge>
                  </div>
                  <p className="mt-3 rounded-xl border border-brand-200/70 bg-brand-50/60 p-3 text-sm leading-relaxed text-ink dark:border-brand-800/60 dark:bg-brand-950/30">
                    {mandiData.advisory_hi}
                  </p>
                  {lang === "en" && <p className="mt-2 text-[11px] text-muted">{c.mandi.advisoryHindi}</p>}
                  <dl className="mt-4 space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-3">
                      <dt className="text-muted">{c.mandi.unit}</dt>
                      <dd className="font-medium text-ink">{mandiData.unit}</dd>
                    </div>
                    <div className="flex items-center justify-between gap-3">
                      <dt className="text-muted">{c.mandi.latest}</dt>
                      <dd className="font-medium text-ink">{formatDate(mandiData.latest.date, lang)}</dd>
                    </div>
                    <div className="flex items-center justify-between gap-3">
                      <dt className="text-muted">{c.mandi.source}</dt>
                      <dd className="max-w-[65%]">
                        <SourceBadge source={mandiData.source} compact />
                      </dd>
                    </div>
                  </dl>
                  {mandiData.markets?.length > 0 && (
                    <p className="mt-4 border-t border-line pt-3 text-[11px] leading-relaxed text-muted">
                      {c.mandi.markets}: {mandiData.markets.slice(0, 8).join(", ")}
                      {mandiData.markets.length > 8 && ` +${mandiData.markets.length - 8}`}
                    </p>
                  )}
                  <div className="mt-4 flex flex-wrap gap-1.5 border-t border-line pt-3">
                    <span className="w-full text-[10px] font-bold uppercase tracking-wide text-muted">{c.mandi.askChat}</span>
                    {[`${mandiData.crop_hi} का मंडी भाव बताइए`, "फसल बीमा योजना की जानकारी दीजिए"].map((text) => (
                      <button
                        key={text}
                        type="button"
                        onClick={() => askChat(text)}
                        className="inline-flex items-center gap-1 rounded-full border border-line bg-surface px-2.5 py-1 text-left text-[11px] text-muted transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 dark:hover:bg-brand-950/30 dark:hover:text-brand-200"
                      >
                        <MessageSquare size={11} />
                        {text}
                      </button>
                    ))}
                  </div>
                </Card>
              </div>
            </>
          ) : (
            <Loader label={c.mandi.loading} />
          )}
        </div>
      )}

      {tab === "schemes" && (
        <div className="space-y-5">
          <Card title={c.schemes.formTitle} description={c.schemes.formDesc}>
            <form onSubmit={runSchemes} className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[minmax(0,1.6fr)_auto_auto_auto] xl:items-end">
                <Field label={c.schemes.query} htmlFor="scheme-query">
                  <TextInput
                    id="scheme-query"
                    value={schemeQuery}
                    onChange={(event) => setSchemeQuery(event.target.value)}
                    placeholder={c.schemes.queryPlaceholder}
                  />
                </Field>
                <Field label={c.schemes.category} htmlFor="scheme-category">
                  <Select
                    id="scheme-category"
                    value={schemeCategory}
                    onChange={(event) => setSchemeCategory(event.target.value)}
                    options={[
                      { value: "", label: c.schemes.all },
                      ...Object.entries(c.schemes.categories).map(([value, label]) => ({ value, label })),
                    ]}
                  />
                </Field>
                <Field label={c.schemes.topK} htmlFor="scheme-topk">
                  <Select
                    id="scheme-topk"
                    value={String(schemeTopK)}
                    onChange={(event) => setSchemeTopK(Number(event.target.value))}
                    options={[3, 5, 6].map((value) => ({ value: String(value), label: String(value) }))}
                  />
                </Field>
                <Button type="submit" icon={Landmark} disabled={schemes.loading || !schemeQuery.trim()}>
                  {schemes.loading ? t("common.loading") : c.schemes.run}
                </Button>
              </div>
            </form>
          </Card>

          {schemes.error && (
            <ErrorBanner error={schemes.error} title={c.schemes.error} onRetry={() => runSchemes()} />
          )}

          {schemes.loading && !schemeData ? (
            <PageLoader label={c.schemes.loading} />
          ) : schemeData ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-ink">{c.schemes.results}</h2>
                <Badge tone="neutral">
                  {formatNumber(schemeData.results.length, lang)} · {c.schemes.score}
                </Badge>
              </div>
              {schemeData.results.length ? (
                <div className="space-y-4">
                  {schemeData.results.map((scheme) => (
                    <Card key={scheme.id}>
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="mb-1 flex flex-wrap items-center gap-2">
                            <Badge tone={SCHEME_TONES[scheme.category] ?? "neutral"}>
                              {c.schemes.categories[scheme.category] ?? scheme.category}
                            </Badge>
                            <span className="font-mono text-[10px] uppercase tracking-wide text-muted">{scheme.id}</span>
                          </div>
                          <h3 className="font-display text-lg font-bold text-ink">{scheme.name_hi}</h3>
                          <p className="text-xs text-muted">{scheme.name_en}</p>
                        </div>
                        <Badge tone="brand">
                          {c.schemes.score} · {formatDecimal(scheme.score, 2, lang)}
                        </Badge>
                      </div>

                      <div className="mt-4 rounded-xl border border-brand-200/70 bg-brand-50/50 p-3 text-sm leading-relaxed text-ink dark:border-brand-800/60 dark:bg-brand-950/30">
                        <p className="muted-label mb-1">{c.schemes.benefit}</p>
                        {scheme.benefit_hi}
                      </div>

                      <div className="mt-4 grid gap-4 md:grid-cols-2">
                        <div>
                          <p className="muted-label mb-2">{c.schemes.eligibility}</p>
                          <ul className="space-y-1.5">
                            {scheme.eligibility_hi.map((item) => (
                              <li key={item} className="flex items-start gap-2 text-sm text-ink">
                                <CheckCircle2 size={14} className="mt-1 shrink-0 text-brand-500" />
                                <span>{item}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <p className="muted-label mb-2">{c.schemes.documents}</p>
                          <ul className="space-y-1.5">
                            {scheme.documents_hi.map((item) => (
                              <li key={item} className="flex items-start gap-2 text-sm text-ink">
                                <FileText size={14} className="mt-1 shrink-0 text-earth-500" />
                                <span>{item}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      </div>

                      <div className="mt-4 border-t border-line pt-3">
                        <p className="muted-label mb-1">{c.schemes.apply}</p>
                        <p className="text-sm leading-relaxed text-ink">{scheme.how_to_apply_hi}</p>
                      </div>

                      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs text-muted">
                          {c.schemes.ministry}: {scheme.ministry_hi}
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => askChat(`${scheme.name_hi} ${c.schemes.askChatText}`)}
                            className="btn-secondary px-2.5 py-1.5 text-xs"
                          >
                            <MessageSquare size={13} />
                            {c.schemes.askChat}
                          </button>
                          {scheme.url ? (
                            <a
                              href={scheme.url}
                              target="_blank"
                              rel="noreferrer"
                              className="btn-secondary px-2.5 py-1.5 text-xs"
                            >
                              <ExternalLink size={13} />
                              {t("common.open")}
                            </a>
                          ) : (
                            <span className="max-w-xs text-[11px] text-muted">{c.schemes.noLink}</span>
                          )}
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              ) : (
                <Card>
                  <EmptyState title={c.schemes.noResults} description={c.schemes.noResultsDesc} icon={Landmark} />
                </Card>
              )}
              <p className="text-[11px] text-muted">{c.schemes.note}</p>
            </>
          ) : (
            <Loader label={c.schemes.loading} />
          )}
        </div>
      )}

      {tab === "summarize" && (
        <div className="space-y-5">
          <Card title={c.summarize.formTitle} description={c.summarize.formDesc}>
            <form onSubmit={runSummary} className="space-y-4">
              <Field label={c.summarize.text} htmlFor="summary-text">
                <Textarea
                  id="summary-text"
                  value={summaryText}
                  onChange={(event) => {
                    setSummaryText(event.target.value);
                    setTextFromChat(false);
                  }}
                  className="min-h-36"
                />
                {textFromChat && <span className="mt-1 block text-[11px] text-muted">{c.summarize.fromChat}</span>}
              </Field>
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="flex flex-wrap items-end gap-4">
                  <Field label={c.summarize.method}>
                    <SegmentedControl
                      ariaLabel={c.summarize.method}
                      value={summaryMethod}
                      onChange={setSummaryMethod}
                      options={[
                        { value: "extractive", label: c.summarize.extractive },
                        { value: "embedding", label: c.summarize.embedding },
                      ]}
                    />
                    {summaryMethod === "embedding" && (
                      <span className="mt-1 block text-[11px] text-muted">{c.summarize.methodHint}</span>
                    )}
                  </Field>
                  <Field label={c.summarize.maxSentences} htmlFor="summary-sentences">
                    <Select
                      id="summary-sentences"
                      value={String(maxSentences)}
                      onChange={(event) => setMaxSentences(Number(event.target.value))}
                      options={[2, 3, 4].map((value) => ({ value: String(value), label: String(value) }))}
                    />
                  </Field>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setSummaryText(SAMPLE_SUMMARY);
                      setTextFromChat(false);
                    }}
                  >
                    {c.summarize.sample}
                  </Button>
                  <Button type="submit" icon={Sparkles} disabled={summary.loading || !summaryText.trim()}>
                    {summary.loading ? t("common.loading") : c.summarize.run}
                  </Button>
                </div>
              </div>
            </form>
          </Card>

          {summary.error && (
            <ErrorBanner error={summary.error} title={c.summarize.error} onRetry={() => runSummary()} />
          )}

          {summary.loading && !summaryData ? (
            <PageLoader label={c.summarize.loading} />
          ) : summaryData ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <StatTile
                  label={c.summarize.sentencesIn}
                  value={formatNumber(summaryData.num_sentences_in, lang)}
                  hint={c.summarize.text}
                  icon={FileText}
                />
                <StatTile
                  label={c.summarize.sentencesOut}
                  value={formatNumber(summaryData.num_sentences_out, lang)}
                  hint={c.summarize.summary}
                  icon={Sparkles}
                  tone="harvest"
                />
                <StatTile
                  label={c.summarize.compression}
                  value={formatPercent(summaryData.compression_ratio, 1, lang)}
                  hint={c.summarize.summaryDesc}
                  icon={Minus}
                  tone="earth"
                />
                <StatTile
                  label={c.summarize.methodLabel}
                  value={c.summarize[summaryData.method] ?? summaryData.method}
                  hint={summaryData.note ?? c.summarize.note}
                  icon={Landmark}
                  tone="sky"
                />
              </div>

              <Card title={c.summarize.summary} description={c.summarize.summaryDesc}>
                <p className="rounded-xl border border-brand-200/70 bg-brand-50/60 p-4 text-[15px] leading-relaxed text-ink dark:border-brand-800/60 dark:bg-brand-950/30">
                  {summaryData.summary}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Badge tone="brand">{summaryData.method}</Badge>
                  {summaryData.note && <Badge tone="harvest">{summaryData.note}</Badge>}
                </div>
              </Card>

              <Card title={c.summarize.lengths} description={c.summarize.lengthsDesc}>
                <div className="space-y-4">
                  {[
                    { unit: c.summarize.words, original: summaryData.original_words, short: summaryData.summary_words },
                    { unit: c.summarize.chars, original: summaryData.original_chars, short: summaryData.summary_chars },
                  ].map((row) => (
                    <div key={row.unit} className="space-y-1.5">
                      {[
                        { label: c.summarize.original, value: row.original, bar: "bg-earth-400/70" },
                        { label: c.summarize.summaryShort, value: row.short, bar: "bg-brand-500" },
                      ].map((bar) => (
                        <div key={bar.label} className="flex items-center gap-3 text-xs">
                          <span className="w-16 shrink-0 text-muted">{bar.label}</span>
                          <span className="h-3 flex-1 overflow-hidden rounded-full bg-surface-2">
                            <span
                              className={cn("block h-full rounded-full", bar.bar)}
                              style={{ width: `${Math.max(2, (bar.value / Math.max(row.original, 1)) * 100)}%` }}
                            />
                          </span>
                          <span className="w-28 shrink-0 text-right font-mono tabular-nums text-ink">
                            {formatNumber(bar.value, lang)} {row.unit}
                          </span>
                        </div>
                      ))}
                      <p className="pl-[76px] text-[11px] text-muted">
                        {formatPercent(1 - row.short / Math.max(row.original, 1), 0, lang)} {c.summarize.shorter}
                      </p>
                    </div>
                  ))}
                </div>
              </Card>

              <Card title={c.summarize.sentenceTable} description={c.summarize.sentenceTableDesc}>
                <DataTable
                  caption={c.summarize.sentenceTable}
                  rows={summaryData.sentences.map((sentence) => ({ ...sentence, id: sentence.index }))}
                  columns={[
                    { key: "index", header: c.summarize.index, align: "right", className: "w-12" },
                    {
                      key: "text",
                      header: c.summarize.sentence,
                      render: (row) => (
                        <span className={cn("block max-w-2xl leading-relaxed", row.selected ? "font-medium text-ink" : "text-muted")}>
                          {row.text}
                        </span>
                      ),
                    },
                    {
                      key: "score",
                      header: c.summarize.score,
                      align: "right",
                      render: (row) => (
                        <div className="flex items-center justify-end gap-2">
                          <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-surface-2 sm:block">
                            <span
                              className={cn("block h-full rounded-full", row.selected ? "bg-brand-500" : "bg-earth-400/60")}
                              style={{ width: `${Math.max(3, row.score * 100)}%` }}
                            />
                          </span>
                          <span className="tabular-nums">{formatDecimal(row.score, 2, lang)}</span>
                        </div>
                      ),
                    },
                    {
                      key: "selected",
                      header: c.summarize.selected,
                      render: (row) => (
                        <Badge tone={row.selected ? "brand" : "neutral"}>
                          {row.selected ? c.summarize.selected : c.summarize.notSelected}
                        </Badge>
                      ),
                    },
                  ]}
                  dense
                />
              </Card>
            </>
          ) : (
            <Loader label={c.summarize.loading} />
          )}
        </div>
      )}
    </>
  );
}
