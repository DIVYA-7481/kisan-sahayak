import { useState } from "react";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import { SegmentedControl } from "../components/controls.jsx";
import AnnotationTool from "./ner/AnnotationTool.jsx";
import TryNer from "./ner/TryNer.jsx";
import NerMetrics from "./ner/NerMetrics.jsx";

const PAGE = getPage("ner");
const TAB_KEY = "kisan.ner.tab";

const COPY = {
  hi: {
    title: "NER स्टूडियो",
    subtitle:
      "कृषि वाक्यों को एनोटेट करें (फसल, रोग, लक्षण, भाग, कीटनाशक, उर्वरक, स्थान, मात्रा), CRF और transformer मॉडल आज़माएँ और उनके मेट्रिक्स की तुलना करें।",
    tabs: { annotate: "एनोटेशन", try: "NER आज़माएँ", metrics: "मेट्रिक्स" },
  },
  en: {
    title: "NER studio",
    subtitle:
      "Annotate agricultural sentences (crop, disease, symptom, part, pesticide, fertiliser, location, dosage), try the CRF and transformer models and compare their metrics.",
    tabs: { annotate: "Annotate", try: "Try NER", metrics: "Metrics" },
  },
};

export default function NerStudio() {
  const { lang, theme } = usePreferences();
  const c = COPY[lang];
  const [tab, setTab] = useState(() => localStorage.getItem(TAB_KEY) || "annotate");

  const changeTab = (value) => {
    setTab(value);
    localStorage.setItem(TAB_KEY, value);
  };

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={false}
        actions={
          <SegmentedControl
            ariaLabel={c.title}
            value={tab}
            onChange={changeTab}
            options={Object.entries(c.tabs).map(([value, label]) => ({ value, label }))}
          />
        }
      />
      {tab === "annotate" && <AnnotationTool lang={lang} />}
      {tab === "try" && <TryNer lang={lang} />}
      {tab === "metrics" && <NerMetrics lang={lang} theme={theme} />}
    </>
  );
}
