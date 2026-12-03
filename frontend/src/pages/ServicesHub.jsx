import { useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  ExternalLink,
  FileText,
  Landmark,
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
import { mandiPrice, schemesSearch, summarizeText } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { chartTheme } from "../lib/chartTheme.js";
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
      formDesc: "Agmarknet-शैली का नमूना भाव; दिनों की संख्या बढ़ाकर रुझान देखें।",
      crop: "फसल",
      market: "मंडी (वैकल्पिक)",
      marketPlaceholder: "जैसे: अजमेर मंडी",
      state: "राज्य (वैकल्पिक)",
      statePlaceholder: "जैसे: राजस्थान",
      days: "दिन",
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
      note: "नमूना भाव केवल UI प्रदर्शन के लिए हैं; वास्तविक Agmarknet डेटा बाद में इसी contract से आएगा।",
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
      resultsDesc: "स्कोर के अनुसार क्रमबद्ध; यह नमूना योजना सूची है।",
      benefit: "लाभ",
      eligibility: "पात्रता",
      documents: "आवश्यक दस्तावेज़",
      apply: "आवेदन कैसे करें",
      ministry: "मंत्रालय",
      score: "मेल स्कोर",
      noResults: "कोई योजना नहीं मिली",
      noResultsDesc: "कीवर्ड बदलें या श्रेणी हटाएँ। नमूना सूची में छह योजनाएँ हैं।",
      loading: "योजनाएँ खोजी जा रही हैं…",
      error: "योजना परिणाम नहीं मिले",
      note: "योजना विवरण नमूना है; आवेदन से पहले आधिकारिक पोर्टल पर पुष्टि करें।",
      categories: {
        income_support: "आय सहायता",
        insurance: "बीमा",
        credit: "ऋण",
        energy: "ऊर्जा",
        soil: "मृदा",
        irrigation: "सिंचाई",
      },
    },
    summarize: {
      formTitle: "पाठ का सारांश",
      formDesc: "हिन्दी कृषि पाठ चिपकाएँ; extractive सारांश महत्वपूर्ण वाक्य चुनता है।",
      text: "पाठ",
      sample: "नमूना पाठ",
      maxSentences: "वाक्य",
      method: "विधि",
      extractive: "Extractive",
      abstractive: "Abstractive",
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
      note: "Abstractive विकल्प अभी extractive परिणाम लौटाता है; नोट में यह स्पष्ट किया जाता है।",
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
      formDesc: "Agmarknet-style sample prices; increase the day range to see the trend.",
      crop: "Crop",
      market: "Market (optional)",
      marketPlaceholder: "e.g. Ajmer mandi",
      state: "State (optional)",
      statePlaceholder: "e.g. Rajasthan",
      days: "Days",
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
      note: "Sample prices are for UI demonstration only; real Agmarknet data will arrive through the same contract.",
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
      resultsDesc: "Ordered by score; this is a sample scheme list.",
      benefit: "Benefit",
      eligibility: "Eligibility",
      documents: "Documents required",
      apply: "How to apply",
      ministry: "Ministry",
      score: "Match score",
      noResults: "No schemes found",
      noResultsDesc: "Change the keyword or clear the category. The sample list contains six schemes.",
      loading: "Searching schemes…",
      error: "Could not load schemes",
      note: "Scheme details are samples; verify on the official portal before applying.",
      categories: {
        income_support: "Income support",
        insurance: "Insurance",
        credit: "Credit",
        energy: "Energy",
        soil: "Soil",
        irrigation: "Irrigation",
      },
    },
    summarize: {
      formTitle: "Summarise a passage",
      formDesc: "Paste a Hindi agriculture passage; the extractive method picks the most important sentences.",
      text: "Passage",
      sample: "Load sample",
      maxSentences: "Sentences",
      method: "Method",
      extractive: "Extractive",
      abstractive: "Abstractive",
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
      note: "The abstractive option currently returns the extractive result and says so in its note.",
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

const CROPS = [
  { value: "गेहूं", hi: "गेहूं", en: "Wheat" },
  { value: "धान", hi: "धान", en: "Paddy" },
  { value: "मक्का", hi: "मक्का", en: "Maize" },
  { value: "चना", hi: "चना", en: "Chickpea" },
  { value: "सरसों", hi: "सरसों", en: "Mustard" },
  { value: "कपास", hi: "कपास", en: "Cotton" },
  { value: "टमाटर", hi: "टमाटर", en: "Tomato" },
  { value: "आलू", hi: "आलू", en: "Potato" },
  { value: "प्याज", hi: "प्याज", en: "Onion" },
];

const SCHEME_TONES = {
  income_support: "brand",
  insurance: "sky",
  credit: "harvest",
  energy: "violet",
  soil: "earth",
  irrigation: "brand",
};

const SAMPLE_SUMMARY =
  "गेहूं की फसल में पीला रतुआ रोग पत्तियों पर पीले रंग की धारियों के रूप में दिखाई देता है। " +
  "रोग बढ़ने पर पत्तियाँ सूख जाती हैं और उत्पादन कम हो जाता है। " +
  "किसान भाई समय पर फसल की जाँच करें और कृषि विशेषज्ञ की सलाह से उपयुक्त फफूंदनाशक का छिड़काव करें। " +
  "छिड़काव करते समय मास्क और दस्ताने पहनें तथा बच्चों और पशुओं को खेत से दूर रखें।";

const INITIAL_MANDI = { crop: "गेहूं", market: "", state: "", days: 7 };

export default function ServicesHub() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const [tab, setTab] = useState("mandi");

  const [mandiForm, setMandiForm] = useState(INITIAL_MANDI);
  const [schemeQuery, setSchemeQuery] = useState("फसल बीमा");
  const [schemeCategory, setSchemeCategory] = useState("");
  const [schemeTopK, setSchemeTopK] = useState(3);
  const [summaryText, setSummaryText] = useState(SAMPLE_SUMMARY);
  const [maxSentences, setMaxSentences] = useState(2);
  const [summaryMethod, setSummaryMethod] = useState("extractive");

  const mandi = useRequest(mandiPrice, {
    immediate: true,
    initialArgs: [{ crop: INITIAL_MANDI.crop, market: null, state: null, days: INITIAL_MANDI.days }],
  });
  const schemes = useRequest(schemesSearch, {
    immediate: true,
    initialArgs: [{ query: "फसल बीमा", category: null, top_k: 3 }],
  });
  const summary = useRequest(summarizeText, {
    immediate: true,
    initialArgs: [{ text: SAMPLE_SUMMARY, max_sentences: 2, method: "extractive" }],
  });

  const runMandi = (event) => {
    event?.preventDefault();
    mandi
      .execute({
        crop: mandiForm.crop,
        market: mandiForm.market.trim() || null,
        state: mandiForm.state.trim() || null,
        days: mandiForm.days,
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
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[1.2fr_1.2fr_1.2fr_auto_auto] xl:items-end">
                <Field label={c.mandi.crop} htmlFor="mandi-crop">
                  <Select
                    id="mandi-crop"
                    value={mandiForm.crop}
                    onChange={(event) => setMandiForm((current) => ({ ...current, crop: event.target.value }))}
                    options={CROPS.map((crop) => ({
                      value: crop.value,
                      label: lang === "hi" ? crop.hi : `${crop.en} · ${crop.hi}`,
                    }))}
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
                <Field label={c.mandi.state} htmlFor="mandi-state">
                  <TextInput
                    id="mandi-state"
                    value={mandiForm.state}
                    onChange={(event) => setMandiForm((current) => ({ ...current, state: event.target.value }))}
                    placeholder={c.mandi.statePlaceholder}
                  />
                </Field>
                <Field label={c.mandi.days} htmlFor="mandi-days">
                  <Select
                    id="mandi-days"
                    value={String(mandiForm.days)}
                    onChange={(event) => setMandiForm((current) => ({ ...current, days: Number(event.target.value) }))}
                    options={[7, 14, 30].map((value) => ({ value: String(value), label: String(value) }))}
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
                    <LineChart data={mandiSeries} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                      <CartesianGrid stroke={colors.grid} />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} stroke={colors.axis} />
                      <YAxis
                        tick={{ fontSize: 11 }}
                        stroke={colors.axis}
                        tickFormatter={(value) => formatNumber(value, lang)}
                        width={64}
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
                        dot={false}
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
                  <p className="mt-4 border-t border-line pt-3 text-[11px] leading-relaxed text-muted">{c.mandi.note}</p>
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
                        {scheme.url && (
                          <a
                            href={scheme.url}
                            target="_blank"
                            rel="noreferrer"
                            className="btn-secondary px-2.5 py-1.5 text-xs"
                          >
                            <ExternalLink size={13} />
                            {t("common.open")}
                          </a>
                        )}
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
                  onChange={(event) => setSummaryText(event.target.value)}
                  className="min-h-36"
                />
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
                        { value: "abstractive", label: c.summarize.abstractive },
                      ]}
                    />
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
                  <Button variant="ghost" size="sm" onClick={() => setSummaryText(SAMPLE_SUMMARY)}>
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
                  value={summaryData.method === "abstractive" ? c.summarize.abstractive : c.summarize.extractive}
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
