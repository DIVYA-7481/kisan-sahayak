import { useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Layers,
  RefreshCw,
  Search,
  Sparkles,
  Waypoints,
} from "lucide-react";
import { embeddingCompare, embeddingProject } from "../api/client";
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
import Loader, { PageLoader } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import EmptyState from "../components/EmptyState.jsx";
import { ExampleChips, Field, SegmentedControl, Select, TextInput } from "../components/controls.jsx";

const PAGE = getPage("embeddings");
const PRESET_WORD = "टमाटर";
const CATEGORY_ORDER = ["crop", "disease", "pesticide", "other"];
const CATEGORY_TONES = { crop: "brand", disease: "red", pesticide: "violet", other: "neutral" };

const COPY = {
  hi: {
    title: "एम्बेडिंग एक्सप्लोरर",
    subtitle:
      "FastText और Word2Vec के पड़ोसी शब्दों की तुलना करें और शब्द-सदिशों को 2D में देखें। रंग शब्द की श्रेणी दर्शाते हैं।",
    query: "शब्द खोजें",
    queryDesc: "हिन्दी शब्द लिखें; दोनों मॉडलों के पड़ोसी एक साथ दिखेंगे।",
    word: "हिन्दी शब्द",
    wordHint: "एक शब्द या छोटा वाक्यांश",
    topK: "शीर्ष K",
    run: "तुलना करें",
    examples: "उदाहरण",
    preset: "जाँच: टमाटर अन्य फसलों के पास होना चाहिए",
    presetHint: "यह प्रीसेट दोनों मॉडलों के शीर्ष पड़ोसियों में फसल श्रेणी के शब्द खोजता है।",
    checkPassTitle: "प्रीसेट जाँच सफल",
    checkFailTitle: "प्रीसेट जाँच अधूरी",
    checkPass: (count, words) =>
      `टमाटर के शीर्ष पड़ोसियों में ${count} फसल शब्द मिले: ${words}।`,
    checkFail:
      "टमाटर के शीर्ष पड़ोसियों में कोई फसल श्रेणी का शब्द नहीं मिला।",
    checkFailHint:
      "यह छोटे प्रशिक्षण कॉर्पस की सीमा है। अधिक साफ़ हिन्दी कृषि पाठ जोड़कर मॉडल फिर से प्रशिक्षित करें।",
    smallCorpus: "छोटा प्रशिक्षण कॉर्पस",
    sampleCorpus: "नमूना शब्दावली",
    docs: "दस्तावेज़",
    sentences: "वाक्य",
    tokens: "टोकन",
    vocab: "शब्दावली",
    resultWord: "खोजा गया शब्द",
    fastTop: "FastText शीर्ष पड़ोसी",
    w2vTop: "Word2Vec शीर्ष पड़ोसी",
    overlap: "साझा पड़ोसी",
    overlapHint: (count) => `${count} शब्द दोनों सूचियों में`,
    sameTop: "शीर्ष शब्द समान",
    differentTop: "शीर्ष शब्द अलग",
    fasttextDesc: "उप-शब्द n-grams; अज्ञात शब्दों का भी अनुमान।",
    word2vecDesc: "पूर्ण-शब्द सदिश; केवल ज्ञात शब्दों के पड़ोसी।",
    inVocab: "शब्दावली में",
    oov: "शब्दावली से बाहर",
    subword: "उप-शब्द fallback",
    subwordNote: "यह शब्द शब्दावली में नहीं था; FastText ने character n-grams से पड़ोसी सुझाए।",
    rank: "रैंक",
    neighbour: "पड़ोसी",
    category: "श्रेणी",
    score: "स्कोर",
    noNeighbours: "कोई पड़ोसी नहीं",
    noNeighboursDesc: "इस शब्द के लिए उपलब्ध सदिश से कोई पड़ोसी नहीं मिला।",
    oovW2v: "Word2Vec इस शब्द को नहीं जानता। FastText चुनकर उप-शब्द fallback देखें।",
    loading: "एम्बेडिंग लोड हो रही हैं…",
    error: "एम्बेडिंग अनुरोध विफल",
    plotTitle: "शब्द-सदिश मानचित्र",
    plotDesc: "2D प्रक्षेपण; बिंदु पर हॉवर करें और पड़ोसी देखने के लिए क्लिक करें।",
    model: "मॉडल",
    method: "विधि",
    topN: "कितने शब्द",
    pca: "PCA",
    tsne: "t-SNE",
    plotError: "प्रक्षेपण उपलब्ध नहीं",
    loadingPlot: "प्रक्षेपण बन रहा है…",
    plotEmpty: "कोई उपयोगी शब्द नहीं मिला",
    plotEmptyDesc: "चुने गए शब्दों के लिए सदिश नहीं मिले। अधिक पाठ जोड़कर मॉडल फिर से प्रशिक्षित करें।",
    plotted: (count) => `${count} शब्द प्रक्षेपित`,
    explained: "समझाया गया विचरण",
    skipped: (count) => `${count} शब्द छोड़े गए`,
    clickHint: "किसी बिंदु पर क्लिक करके उसके पड़ोसी देखें।",
    crop: "फसल",
    disease: "रोग",
    pesticide: "कीटनाशक",
    other: "अन्य",
    mock: "नमूना सदिश",
    real: "प्रशिक्षित सदिश",
  },
  en: {
    title: "Embeddings explorer",
    subtitle:
      "Compare FastText and Word2Vec neighbours and inspect word vectors in 2D. Colours show the word category.",
    query: "Search a word",
    queryDesc: "Enter a Hindi word to see neighbours from both models side by side.",
    word: "Hindi word",
    wordHint: "One word or a short phrase",
    topK: "Top K",
    run: "Compare",
    examples: "Examples",
    preset: "Check: टमाटर should be near other crops",
    presetHint: "This preset looks for crop-category words among the top neighbours of टमाटर in both models.",
    checkPassTitle: "Preset check passed",
    checkFailTitle: "Preset check incomplete",
    checkPass: (count, words) => `Found ${count} crop word(s) near टमाटर: ${words}.`,
    checkFail: "No crop-category word appeared among the top neighbours of टमाटर.",
    checkFailHint:
      "This is a limitation of the small training corpus. Add more cleaned Hindi agricultural text and retrain the models.",
    smallCorpus: "Small training corpus",
    sampleCorpus: "Sample vocabulary",
    docs: "Documents",
    sentences: "Sentences",
    tokens: "Tokens",
    vocab: "Vocabulary",
    resultWord: "Queried word",
    fastTop: "FastText top neighbour",
    w2vTop: "Word2Vec top neighbour",
    overlap: "Shared neighbours",
    overlapHint: (count) => `${count} word(s) in both lists`,
    sameTop: "Same top word",
    differentTop: "Different top word",
    fasttextDesc: "Subword n-grams; can answer unseen words.",
    word2vecDesc: "Whole-word vectors; known words only.",
    inVocab: "In vocabulary",
    oov: "Out of vocabulary",
    subword: "Subword fallback",
    subwordNote: "This word was out of vocabulary; FastText used character n-grams to propose neighbours.",
    rank: "Rank",
    neighbour: "Neighbour",
    category: "Category",
    score: "Score",
    noNeighbours: "No neighbours",
    noNeighboursDesc: "No neighbours were found for this word.",
    oovW2v: "Word2Vec does not know this word. Choose FastText to try the subword fallback.",
    loading: "Loading embeddings…",
    error: "Embedding request failed",
    plotTitle: "Word vector map",
    plotDesc: "2D projection; hover a point and click to inspect its neighbours.",
    model: "Model",
    method: "Method",
    topN: "Words",
    pca: "PCA",
    tsne: "t-SNE",
    plotError: "Projection unavailable",
    loadingPlot: "Building projection…",
    plotEmpty: "No usable words",
    plotEmptyDesc: "No vectors were found for the selected words. Add more text and retrain the models.",
    plotted: (count) => `${count} words plotted`,
    explained: "Explained variance",
    skipped: (count) => `${count} word(s) skipped`,
    clickHint: "Click a point to inspect its neighbours.",
    crop: "Crops",
    disease: "Diseases",
    pesticide: "Pesticides",
    other: "Other",
    mock: "Sample vectors",
    real: "Trained vectors",
  },
};

const MODELS = [
  { value: "fasttext", label: "FastText" },
  { value: "word2vec", label: "Word2Vec" },
];

const METHODS = [
  { value: "pca", label: "PCA" },
  { value: "tsne", label: "t-SNE" },
];

const EXAMPLES = ["गेहूं", "धान", "रतुआ", "यूरिया", "कीटनाशक", "टमाटर"];

// "PC 1 (12.3% variance)" for PCA, "t-SNE 1" for t-SNE (whose axes have no units or meaning of their own).
function projectionAxisTitle(projection, index, lang) {
  if (projection?.method === "tsne") return pick(lang, `t-SNE आयाम ${index + 1}`, `t-SNE dimension ${index + 1}`);
  const variance = projection?.explained_variance?.[index];
  const share = variance == null ? "" : ` (${(variance * 100).toFixed(1)}% ${pick(lang, "विचरण", "variance")})`;
  return `${pick(lang, "मुख्य घटक", "Principal component")} ${index + 1}${share}`;
}

const INITIAL = { word: "गेहूं", topK: 10, model: "fasttext", method: "pca", topN: 200 };

function ScatterTooltip({ active, payload, labels, oovLabel }) {
  if (!active || !payload?.length) return null;
  const point = payload[0].payload;
  if (!point?.word) return null;
  return (
    <div className="rounded-xl border border-line bg-surface px-3 py-2 text-xs shadow-lift">
      <p className="font-semibold text-ink">{point.word}</p>
      <p className="mt-0.5 text-muted">
        {labels[point.category] || point.category}
        {point.in_vocab === false ? ` · ${oovLabel}` : ""}
      </p>
    </div>
  );
}

function NeighbourTable({ result, c, labels, lang, modelLabel, description }) {
  const rows = (result?.neighbors ?? []).map((neighbor, index) => ({
    ...neighbor,
    rank: index + 1,
  }));
  const outOfVocab = result && !result.in_vocab;
  const emptyDescription =
    outOfVocab && result.model === "word2vec"
      ? c.oovW2v
      : outOfVocab
        ? c.subwordNote
        : c.noNeighboursDesc;

  return (
    <Card
      title={modelLabel}
      description={description}
      actions={
        <Badge tone={outOfVocab ? "harvest" : "brand"} dot>
          {outOfVocab ? c.oov : c.inVocab}
        </Badge>
      }
    >
      <DataTable
        caption={`${modelLabel} — ${c.neighbour}`}
        rows={rows}
        emptyTitle={c.noNeighbours}
        emptyDescription={emptyDescription}
        columns={[
          { key: "rank", header: c.rank, align: "right", className: "w-12" },
          {
            key: "word",
            header: c.neighbour,
            render: (row) => <span className="font-medium">{row.word}</span>,
          },
          {
            key: "category",
            header: c.category,
            render: (row) => (
              <Badge tone={CATEGORY_TONES[row.category] ?? "neutral"}>{labels[row.category] || row.category}</Badge>
            ),
          },
          {
            key: "score",
            header: c.score,
            align: "right",
            render: (row) => (
              <div className="flex items-center justify-end gap-2">
                <span className="hidden h-1.5 w-14 overflow-hidden rounded-full bg-surface-2 sm:block">
                  <span
                    className="block h-full rounded-full bg-brand-500"
                    style={{ width: `${Math.max(4, row.score * 100)}%` }}
                  />
                </span>
                <span className="tabular-nums">{formatDecimal(row.score, 3, lang)}</span>
              </div>
            ),
          },
        ]}
        dense
      />
      {result?.subword_fallback && (
        <p className="mt-3 flex items-start gap-1.5 text-xs leading-relaxed text-muted">
          <Sparkles size={13} className="mt-0.5 shrink-0 text-harvest-600" />
          {c.subwordNote}
        </p>
      )}
    </Card>
  );
}

export default function EmbeddingsExplorer() {
  const { lang, theme, t } = usePreferences();
  const c = COPY[lang];
  const colors = chartTheme(theme);
  const labels = {
    crop: c.crop,
    disease: c.disease,
    pesticide: c.pesticide,
    other: c.other,
  };
  const categoryColors = {
    crop: colors.palette[0],
    disease: colors.palette[5],
    pesticide: colors.palette[3],
    other: colors.palette[1],
  };

  const [word, setWord] = useState(INITIAL.word);
  const [topK, setTopK] = useState(INITIAL.topK);
  const [projectModel, setProjectModel] = useState(INITIAL.model);
  const [method, setMethod] = useState(INITIAL.method);
  const [topN, setTopN] = useState(INITIAL.topN);
  const [check, setCheck] = useState(null);

  const {
    data: compareData,
    loading: compareLoading,
    error: compareError,
    execute: executeCompare,
  } = useRequest(embeddingCompare, {
    immediate: true,
    initialArgs: [{ word: INITIAL.word, top_k: INITIAL.topK }],
  });

  const {
    data: projectionData,
    loading: projectionLoading,
    error: projectionError,
    execute: executeProject,
  } = useRequest(embeddingProject, {
    immediate: true,
    initialArgs: [{ model: INITIAL.model, method: INITIAL.method, top_n: INITIAL.topN }],
  });

  const runCompare = (body = { word, top_k: topK }) => {
    if (!body.word?.trim()) return;
    executeCompare(body).catch(() => {});
  };

  const runProject = (body = { model: projectModel, method, top_n: topN }) => {
    executeProject(body).catch(() => {});
  };

  const submit = (event) => {
    event.preventDefault();
    setCheck(null);
    runCompare();
  };

  const pickExample = (example) => {
    setWord(example);
    setCheck(null);
    runCompare({ word: example, top_k: topK });
  };

  const changeProjectModel = (value) => {
    setProjectModel(value);
    runProject({ model: value, method, top_n: topN });
  };

  const changeMethod = (value) => {
    setMethod(value);
    runProject({ model: projectModel, method: value, top_n: topN });
  };

  const changeTopN = (value) => {
    setTopN(value);
    runProject({ model: projectModel, method, top_n: value });
  };

  const inspectPoint = (point) => {
    const clicked = point?.word || point?.payload?.word;
    if (!clicked) return;
    setWord(clicked);
    setCheck(null);
    runCompare({ word: clicked, top_k: topK });
  };

  const runPresetCheck = async () => {
    setWord(PRESET_WORD);
    setCheck(null);
    try {
      const result = await executeCompare({ word: PRESET_WORD, top_k: topK });
      const crops = [];
      for (const model of result.models) {
        for (const neighbor of model.neighbors) {
          if (neighbor.category === "crop" && !crops.includes(neighbor.word)) {
            crops.push(neighbor.word);
          }
        }
      }
      setCheck({ ok: crops.length > 0, crops });
    } catch {
      setCheck(null);
    }
  };

  const refreshAll = () => {
    setCheck(null);
    runCompare();
    runProject();
  };

  const groupedPoints = useMemo(() => {
    const groups = Object.fromEntries(CATEGORY_ORDER.map((key) => [key, []]));
    for (const point of projectionData?.points ?? []) {
      (groups[point.category] ?? groups.other).push(point);
    }
    return groups;
  }, [projectionData]);

  const corpusInfo = compareData?.corpus ?? projectionData?.corpus;
  const fasttextResult = compareData?.models?.find((item) => item.model === "fasttext") ?? compareData?.models?.[0];
  const word2vecResult = compareData?.models?.find((item) => item.model === "word2vec") ?? compareData?.models?.[1];
  const overlapCount = compareData?.overlap?.length ?? 0;
  const plotNote = projectionData
    ? [
        c.plotted(formatNumber(projectionData.points.length, lang)),
        projectionData.explained_variance?.length
          ? `${c.explained}: ${projectionData.explained_variance
              .map((value) => formatPercent(value, 1, lang))
              .join(" / ")}`
          : null,
        projectionData.skipped_words?.length ? c.skipped(projectionData.skipped_words.length) : null,
        c.clickHint,
      ]
        .filter(Boolean)
        .join(" · ")
    : c.clickHint;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={compareData ? compareData.mock : true}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={refreshAll} disabled={compareLoading || projectionLoading}>
            {t("common.refresh")}
          </Button>
        }
      />

      <Card title={c.query} description={c.queryDesc} className="mb-5">
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-[minmax(0,1.5fr)_auto_auto] md:items-end">
            <Field label={c.word} hint={c.wordHint} htmlFor="embedding-word">
              <TextInput
                id="embedding-word"
                value={word}
                onChange={(event) => setWord(event.target.value)}
                placeholder="गेहूं"
                autoComplete="off"
              />
            </Field>
            <Field label={c.topK} htmlFor="embedding-topk">
              <Select
                id="embedding-topk"
                value={String(topK)}
                onChange={(event) => setTopK(Number(event.target.value))}
                options={[5, 8, 10, 15].map((value) => ({ value: String(value), label: String(value) }))}
              />
            </Field>
            <Button type="submit" icon={Search} disabled={compareLoading || !word.trim()}>
              {compareLoading ? t("common.loading") : c.run}
            </Button>
          </div>

          <ExampleChips label={c.examples} items={EXAMPLES} onPick={pickExample} />

          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-harvest-200 bg-harvest-50/50 px-3 py-2.5 dark:border-harvest-800/60 dark:bg-harvest-950/20">
            <Sparkles size={15} className="shrink-0 text-harvest-700 dark:text-harvest-300" />
            <p className="min-w-0 flex-1 text-xs text-muted">{c.presetHint}</p>
            <Button variant="secondary" size="sm" onClick={runPresetCheck} disabled={compareLoading}>
              {c.preset}
            </Button>
          </div>

          {check && (
            <div
              className={cn(
                "rounded-xl border px-3 py-2.5 text-xs",
                check.ok
                  ? "border-brand-200 bg-brand-50/70 text-brand-900 dark:border-brand-800 dark:bg-brand-950/30 dark:text-brand-100"
                  : "border-harvest-200 bg-harvest-50/70 text-harvest-900 dark:border-harvest-800 dark:bg-harvest-950/30 dark:text-harvest-100",
              )}
            >
              <p className="flex items-center gap-1.5 font-semibold">
                {check.ok ? <CheckCircle2 size={14} /> : <AlertTriangle size={14} />}
                {check.ok ? c.checkPassTitle : c.checkFailTitle}
              </p>
              <p className="mt-1 leading-relaxed opacity-90">
                {check.ok ? c.checkPass(check.crops.length, check.crops.join(", ")) : c.checkFail}
              </p>
              {!check.ok && <p className="mt-1 leading-relaxed opacity-75">{c.checkFailHint}</p>}
            </div>
          )}
        </form>
      </Card>

      {corpusInfo?.warning && (
        <div className="mb-5 flex items-start gap-3 rounded-2xl border border-harvest-200 bg-harvest-50/60 px-4 py-3 text-sm text-harvest-950 dark:border-harvest-800/60 dark:bg-harvest-950/25 dark:text-harvest-100">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-harvest-700 dark:text-harvest-300" />
          <div className="min-w-0">
            <p className="font-semibold">{corpusInfo.small_corpus ? c.smallCorpus : c.sampleCorpus}</p>
            <p className="mt-0.5 text-xs leading-relaxed opacity-90">{corpusInfo.warning}</p>
            <p className="mt-1 text-[11px] tabular-nums opacity-75">
              {c.docs}: {formatNumber(corpusInfo.num_docs, lang)} · {c.sentences}:{" "}
              {formatNumber(corpusInfo.num_sentences, lang)} · {c.tokens}: {formatNumber(corpusInfo.num_tokens, lang)} ·{" "}
              {c.vocab}: {formatNumber(corpusInfo.vocab_size, lang)}
            </p>
          </div>
        </div>
      )}

      {compareError && (
        <ErrorBanner error={compareError} title={c.error} onRetry={() => runCompare()} className="mb-5" />
      )}

      {compareLoading && !compareData ? (
        <PageLoader label={c.loading} />
      ) : compareData ? (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile label={c.resultWord} value={compareData.word} hint={compareData.mock ? c.mock : c.real} icon={Compass} />
            <StatTile
              label={c.fastTop}
              value={fasttextResult?.neighbors?.[0]?.word ?? "—"}
              hint={
                fasttextResult?.neighbors?.[0]
                  ? formatDecimal(fasttextResult.neighbors[0].score, 3, lang)
                  : c.noNeighbours
              }
              icon={Layers}
              tone="earth"
            />
            <StatTile
              label={c.w2vTop}
              value={word2vecResult?.neighbors?.[0]?.word ?? "—"}
              hint={
                word2vecResult?.neighbors?.[0]
                  ? formatDecimal(word2vecResult.neighbors[0].score, 3, lang)
                  : word2vecResult?.in_vocab
                    ? c.noNeighbours
                    : c.oov
              }
              icon={Waypoints}
              tone="sky"
            />
            <StatTile
              label={c.overlap}
              value={formatPercent(compareData.overlap_pct, 0, lang)}
              hint={c.overlapHint(overlapCount)}
              icon={Sparkles}
              tone="harvest"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={compareData.same_top ? "brand" : "neutral"} dot>
              {compareData.same_top ? c.sameTop : c.differentTop}
            </Badge>
            <span className="text-xs text-muted">{compareData.note || c.clickHint}</span>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <NeighbourTable
              result={fasttextResult}
              c={c}
              labels={labels}
              lang={lang}
              modelLabel="FastText"
              description={c.fasttextDesc}
            />
            <NeighbourTable
              result={word2vecResult}
              c={c}
              labels={labels}
              lang={lang}
              modelLabel="Word2Vec"
              description={c.word2vecDesc}
            />
          </div>
        </div>
      ) : (
        <Loader label={c.loading} />
      )}

      <div className="mt-5 space-y-5">
        {projectionError && (
          <ErrorBanner error={projectionError} title={c.plotError} onRetry={() => runProject()} />
        )}

        <ChartCard
          title={c.plotTitle}
          description={c.plotDesc}
          height={440}
          note={plotNote}
          action={
            <div className="flex flex-wrap items-center gap-2">
              <SegmentedControl
                ariaLabel={c.model}
                size="sm"
                value={projectModel}
                onChange={changeProjectModel}
                options={MODELS}
              />
              <SegmentedControl
                ariaLabel={c.method}
                size="sm"
                value={method}
                onChange={changeMethod}
                options={METHODS}
              />
              <Select
                aria-label={c.topN}
                className="w-24"
                value={String(topN)}
                onChange={(event) => changeTopN(Number(event.target.value))}
                options={[100, 200, 300, 500].map((value) => ({ value: String(value), label: `${value}` }))}
              />
            </div>
          }
        >
          {projectionLoading && !projectionData ? (
            <div className="grid h-full place-items-center">
              <Loader label={c.loadingPlot} />
            </div>
          ) : projectionData?.points?.length ? (
            <div className={cn("h-full transition-opacity", projectionLoading && "opacity-50")}>
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 12, right: 16, bottom: 8, left: 8 }}>
                  <CartesianGrid stroke={colors.grid} strokeDasharray="3 3" />
                  <XAxis
                    type="number"
                    dataKey="x"
                    tick={false}
                    axisLine={false}
                    tickLine={false}
                    height={24}
                    label={xTitle(projectionAxisTitle(projectionData, 0, lang), colors)}
                  />
                  <YAxis
                    type="number"
                    dataKey="y"
                    tick={false}
                    axisLine={false}
                    tickLine={false}
                    width={24}
                    label={yTitle(projectionAxisTitle(projectionData, 1, lang), colors)}
                  />
                  <Tooltip
                    cursor={{ strokeDasharray: "3 3" }}
                    content={<ScatterTooltip labels={labels} oovLabel={c.oov} />}
                  />
                  <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
                  {CATEGORY_ORDER.filter((key) => groupedPoints[key]?.length).map((key) => (
                    <Scatter
                      key={key}
                      name={labels[key]}
                      data={groupedPoints[key]}
                      fill={categoryColors[key]}
                      isAnimationActive={false}
                      onClick={inspectPoint}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="grid h-full place-items-center">
              <EmptyState title={c.plotEmpty} description={c.plotEmptyDesc} icon={Compass} />
            </div>
          )}
        </ChartCard>
      </div>
    </>
  );
}
