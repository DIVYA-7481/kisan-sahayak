import { Link, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import CorpusAnalysis from "./pages/CorpusAnalysis.jsx";
import EmbeddingsExplorer from "./pages/EmbeddingsExplorer.jsx";
import LanguageModels from "./pages/LanguageModels.jsx";
import NerStudio from "./pages/NerStudio.jsx";
import IntentClassifier from "./pages/IntentClassifier.jsx";
import RetrievalComparison from "./pages/RetrievalComparison.jsx";
import Chatbot from "./pages/Chatbot.jsx";
import ServicesHub from "./pages/ServicesHub.jsx";
import EvaluationReport from "./pages/EvaluationReport.jsx";

function NotFound() {
  return (
    <div className="py-16 text-center">
      <p className="text-lg font-semibold">पेज नहीं मिला · Page not found</p>
      <Link className="mt-2 inline-block text-brand-700 underline" to="/corpus">
        Go to Corpus Analysis
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/corpus" replace />} />
        <Route path="/corpus" element={<CorpusAnalysis />} />
        <Route path="/embeddings" element={<EmbeddingsExplorer />} />
        <Route path="/language-models" element={<LanguageModels />} />
        <Route path="/ner" element={<NerStudio />} />
        <Route path="/intent" element={<IntentClassifier />} />
        <Route path="/retrieval" element={<RetrievalComparison />} />
        <Route path="/chat" element={<Chatbot />} />
        <Route path="/services" element={<ServicesHub />} />
        <Route path="/evaluation" element={<EvaluationReport />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
