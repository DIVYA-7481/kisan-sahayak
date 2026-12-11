import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Bot,
  ChevronDown,
  CornerDownLeft,
  ExternalLink,
  Mic,
  MicOff,
  RefreshCw,
  Send,
  ShieldCheck,
  Square,
  User,
  Volume2,
} from "lucide-react";
import { chatReply } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useSpeechRecognition, useSpeechSynthesis } from "../hooks/useSpeech.js";
import { formatDecimal, formatPercent } from "../lib/format.js";
import { cn } from "../lib/cn.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import SourceBadge from "../components/SourceBadge.jsx";
import { Toggle } from "../components/controls.jsx";
import Highlighted from "./retrieval/Highlighted.jsx";
import { LABEL_STYLES, labelName } from "./ner/labels.js";
import { CATEGORY_TONES } from "./retrieval/methods.js";

const PAGE = getPage("chat");
const DEMO_QUERY = "टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?";
const SERVICES_TABS = { open_mandi: "mandi", open_schemes: "schemes", open_summarizer: "summarize" };
// Must match CONFIDENCE_THRESHOLD in backend/app/nlp/chat.py; shown only as a marker on the confidence bar.
const CONFIDENCE_THRESHOLD = 0.5;

const COPY = {
  hi: {
    title: "चैटबॉट",
    subtitle: "हिन्दी में खेती का सवाल पूछें। हर उत्तर के नीचे देखें कि इरादा, इकाइयाँ और स्रोत कैसे चुने गए।",
    chat: "बातचीत",
    chatDesc: "टाइप करें या माइक से बोलें; उत्तर स्रोतों और आगे के सुझावों के साथ आता है।",
    greeting:
      "नमस्ते! मैं किसान सहायक हूं। फसल रोग, मंडी भाव और सरकारी योजनाओं के बारे में पूछिए।",
    placeholder: "अपना सवाल लिखें… (Shift+Enter से नई पंक्ति)",
    send: "भेजें",
    sending: "भेजा जा रहा है…",
    demo: "डेमो सवाल",
    samples: "नमूना सवाल",
    typing: "किसान सहायक लिख रहा है",
    error: "उत्तर नहीं मिला",
    clear: "नई बातचीत",
    mic: "बोलकर पूछें",
    micStop: "रोकें",
    micListening: "सुन रहा हूँ… बोलिए",
    micUnsupported: "इस ब्राउज़र में आवाज़ पहचान उपलब्ध नहीं है (Chrome या Edge आज़माएँ)।",
    micError: "माइक में समस्या",
    micNote:
      "आवाज़ इनपुट ब्राउज़र की Web Speech API (hi-IN) से चलता है; Chrome में ऑडियो Google के सर्वर पर जाता है। बाद में इसे Whisper या AI4Bharat (IndicConformer) से बदला जा सकता है: ब्राउज़र ऑडियो रिकॉर्ड करके backend के /speech/transcribe जैसे route पर भेजे। useSpeech.js का इंटरफ़ेस वही रहेगा।",
    autoSpeak: "उत्तर बोलकर सुनाएँ",
    autoSpeakDesc: "नया उत्तर आते ही पढ़ा जाएगा (text-to-speech, hi-IN)।",
    noVoice: "इस डिवाइस में हिन्दी आवाज़ नहीं मिली; उच्चारण अलग हो सकता है।",
    speak: "उत्तर सुनें",
    stopSpeak: "रोकें",
    how: "मुझे यह उत्तर कैसे मिला",
    route: "रास्ता",
    routes: {
      retrieval: "रिट्रीवल + सारांश",
      mandi: "मंडी सेवा",
      schemes: "योजना खोज",
      weather: "मौसम जानकारी",
      greeting: "अभिवादन",
      clarify: "स्पष्टीकरण",
      fallback: "फ़ॉलबैक (भरोसा कम)",
    },
    intent: "इरादा",
    confidence: "उत्तर पर भरोसा",
    intentConfidence: "इरादे पर भरोसा",
    threshold: "सीमा",
    entities: "इकाइयाँ",
    noEntities: "कोई इकाई नहीं",
    passages: "रिट्रीव किए गए अंश",
    noPassages: "इस उत्तर में रिट्रीवल का उपयोग नहीं हुआ।",
    matched: "मिले शब्द",
    trace: "pipeline trace",
    mockNote: "नमूना (mock) उत्तर",
    openIn: "खोलें",
    intentLabels: { disease: "रोग", price: "मंडी भाव", scheme: "योजना", weather: "मौसम", general: "सामान्य" },
  },
  en: {
    title: "Chatbot",
    subtitle: "Ask a farming question in Hindi. Under every answer, see how the intent, entities and sources were chosen.",
    chat: "Conversation",
    chatDesc: "Type or speak; each answer comes with sources and next-step suggestions.",
    greeting: "Namaste! I am Kisan Sahayak. Ask me about crop diseases, mandi prices and government schemes.",
    placeholder: "Type your question… (Shift+Enter for a new line)",
    send: "Send",
    sending: "Sending…",
    demo: "Demo question",
    samples: "Sample questions",
    typing: "Kisan Sahayak is typing",
    error: "Could not get a reply",
    clear: "New chat",
    mic: "Ask by voice",
    micStop: "Stop",
    micListening: "Listening… speak now",
    micUnsupported: "Speech recognition is not available in this browser (try Chrome or Edge).",
    micError: "Microphone problem",
    micNote:
      "Voice input uses the browser's Web Speech API (hi-IN); in Chrome the audio is sent to Google's servers. It can be swapped for Whisper or AI4Bharat (IndicConformer) later: the browser records audio and uploads it to a backend route such as /speech/transcribe. The interface of useSpeech.js stays the same.",
    autoSpeak: "Read answers aloud",
    autoSpeakDesc: "New answers are spoken as they arrive (text-to-speech, hi-IN).",
    noVoice: "No Hindi voice was found on this device; pronunciation may differ.",
    speak: "Listen to this answer",
    stopSpeak: "Stop",
    how: "How I got this answer",
    route: "Route",
    routes: {
      retrieval: "Retrieval + summary",
      mandi: "Mandi service",
      schemes: "Scheme finder",
      weather: "Weather guidance",
      greeting: "Greeting",
      clarify: "Clarification",
      fallback: "Fallback (low confidence)",
    },
    intent: "Intent",
    confidence: "Answer confidence",
    intentConfidence: "Intent confidence",
    threshold: "threshold",
    entities: "Entities",
    noEntities: "No entities",
    passages: "Retrieved passages",
    noPassages: "No retrieval was used for this answer.",
    matched: "Matched words",
    trace: "Pipeline trace",
    mockNote: "Sample (mock) answer",
    openIn: "Open",
    intentLabels: { disease: "Disease", price: "Mandi price", scheme: "Scheme", weather: "Weather", general: "General" },
  },
};

const SAMPLES = [
  "आज टमाटर का मंडी भाव क्या है",
  "पीएम-किसान योजना के लिए कैसे आवेदन करें?",
  "गेहूं की पत्तियों पर पीली धारियां दिख रही हैं",
];

const INTENT_TONES = { disease: "red", price: "harvest", scheme: "brand", weather: "sky", general: "neutral" };

const CHIP =
  "rounded-full border border-line bg-surface px-2.5 py-1 text-left text-[11px] text-muted transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 disabled:opacity-50 dark:hover:bg-brand-950/30 dark:hover:text-brand-200";

function splitReply(reply, disclaimer) {
  // The backend appends the safety note to reply_hi so it can never be lost; it is pulled back out here
  // only to style it differently from the answer.
  if (disclaimer && reply.endsWith(disclaimer)) return [reply.slice(0, -disclaimer.length).trim(), disclaimer];
  return [reply, null];
}

function TypingDots({ label }) {
  return (
    <span className="inline-flex items-center gap-2 rounded-2xl rounded-bl-md border border-line bg-surface-2/60 px-4 py-3" role="status">
      <span className="flex items-end gap-1" aria-hidden>
        {[0, 150, 300].map((delay) => (
          <span
            key={delay}
            className="h-1.5 w-1.5 animate-bounce rounded-full bg-brand-500"
            style={{ animationDelay: `${delay}ms` }}
          />
        ))}
      </span>
      <span className="sr-only">{label}</span>
    </span>
  );
}

function ConfidenceBar({ value, label, lang }) {
  return (
    <div>
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="font-mono font-semibold text-ink">{formatPercent(value, 0, lang)}</span>
      </div>
      <div className="relative mt-1 h-2 overflow-hidden rounded-full bg-surface-2">
        <div
          className={cn("h-full rounded-full", value >= CONFIDENCE_THRESHOLD ? "bg-brand-500" : "bg-harvest-500")}
          style={{ width: `${Math.max(2, value * 100)}%` }}
        />
        <span
          className="absolute top-0 h-full w-px bg-ink/50"
          style={{ left: `${CONFIDENCE_THRESHOLD * 100}%` }}
          title={`${CONFIDENCE_THRESHOLD}`}
        />
      </div>
    </div>
  );
}

function Analysis({ meta, c, lang }) {
  return (
    <div className="space-y-4 rounded-xl border border-line bg-surface-2/40 p-3.5 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={meta.fallback ? "harvest" : "brand"}>
          {c.route}: {c.routes[meta.route] ?? meta.route}
        </Badge>
        <Badge tone={INTENT_TONES[meta.intent] ?? "neutral"}>
          {c.intent}: {c.intentLabels[meta.intent] ?? meta.intent}
        </Badge>
        {meta.mock && <Badge tone="harvest">{c.mockNote}</Badge>}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <ConfidenceBar value={meta.confidence} label={`${c.confidence} (${c.threshold} ${CONFIDENCE_THRESHOLD})`} lang={lang} />
        <ConfidenceBar value={meta.intent_confidence} label={c.intentConfidence} lang={lang} />
      </div>

      <div>
        <p className="muted-label mb-1.5">{c.entities}</p>
        <div className="flex flex-wrap gap-1.5">
          {meta.entities.length ? (
            meta.entities.map((entity, index) => (
              <span key={`${entity.start}-${index}`} className={cn("chip border", LABEL_STYLES[entity.label])}>
                {entity.text}
                <span className="text-[9px] font-bold uppercase opacity-80">{labelName(entity.label, lang)}</span>
              </span>
            ))
          ) : (
            <span className="text-muted">{c.noEntities}</span>
          )}
        </div>
      </div>

      <div>
        <p className="muted-label mb-1.5">{c.passages}</p>
        {meta.retrieved.length ? (
          <ol className="space-y-2">
            {meta.retrieved.map((hit) => (
              <li key={hit.doc_id} className="rounded-lg border border-line bg-surface px-3 py-2">
                <div className="flex items-start justify-between gap-2">
                  <span className="font-medium text-ink">{hit.question || hit.title}</span>
                  <span className="shrink-0 font-mono text-[10px] font-semibold text-brand-700 dark:text-brand-300">
                    {formatDecimal(hit.score, 2, lang)}
                  </span>
                </div>
                <p className="mt-1 leading-relaxed text-ink/90">
                  <Highlighted text={hit.answer || hit.snippet} spans={hit.highlights?.filter((s) => s.field === "answer") ?? []} />
                </p>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[10px] text-muted">
                  <Badge tone={CATEGORY_TONES[hit.category] ?? "neutral"}>{hit.category}</Badge>
                  <span className="font-mono">{hit.doc_id}</span>
                  {hit.matched_terms?.length > 0 && (
                    <span>
                      {c.matched}: {hit.matched_terms.join(", ")}
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-muted">{c.noPassages}</p>
        )}
      </div>

      <div>
        <p className="muted-label mb-1.5">{c.trace}</p>
        <ol className="space-y-1">
          {meta.trace.map((step, index) => (
            <li key={`${step.step}-${index}`} className="flex items-start justify-between gap-3">
              <span className="min-w-0">
                <span className="font-semibold text-ink">{step.step}</span>
                <span className="block text-[11px] text-muted">{step.summary}</span>
              </span>
              <span className="shrink-0 font-mono text-[10px] text-muted">{formatDecimal(step.latency_ms, 1, lang)} ms</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function AssistantMessage({ message, c, lang, loading, onFollowUp, speech }) {
  const [open, setOpen] = useState(false);
  const meta = message.meta;
  const [body, disclaimer] = meta ? splitReply(message.content, meta.disclaimer) : [message.content, null];
  const speaking = speech.speaking && speech.speakingId === message.id;

  return (
    <div className="flex gap-3">
      <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
        <Bot size={16} />
      </span>
      <div className="min-w-0 max-w-[92%] space-y-2">
        <div
          className={cn(
            "inline-block rounded-2xl rounded-bl-md border px-4 py-3 text-left text-sm leading-relaxed",
            meta?.fallback ? "border-harvest-300 bg-harvest-50/60 dark:border-harvest-700 dark:bg-harvest-950/20" : "border-line bg-surface-2/60",
          )}
        >
          <p className="whitespace-pre-line text-ink">{body}</p>
          {disclaimer && (
            <p className="mt-3 flex items-start gap-1.5 border-t border-line pt-2.5 text-xs text-harvest-900 dark:text-harvest-200">
              <ShieldCheck size={13} className="mt-0.5 shrink-0" />
              <span>{disclaimer}</span>
            </p>
          )}
        </div>

        {meta && (
          <>
            {meta.entities.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {meta.entities.map((entity, index) => (
                  <span key={`${entity.start}-${index}`} className={cn("chip border text-[11px]", LABEL_STYLES[entity.label])}>
                    {entity.text}
                    <span className="text-[9px] font-bold uppercase opacity-80">{labelName(entity.label, lang)}</span>
                  </span>
                ))}
              </div>
            )}

            {meta.sources.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {meta.sources.map((source, index) => (
                  <SourceBadge key={`${source.name}-${index}`} source={source} compact />
                ))}
              </div>
            )}

            {meta.follow_ups.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {meta.follow_ups.map((followUp) => (
                  <button
                    key={`${followUp.action}-${followUp.text}`}
                    type="button"
                    onClick={() => onFollowUp(followUp)}
                    disabled={loading}
                    className={cn(CHIP, "inline-flex items-center gap-1", followUp.action !== "ask" && "border-brand-200 text-brand-800 dark:text-brand-200")}
                  >
                    {followUp.text}
                    {followUp.action !== "ask" && <ExternalLink size={10} aria-label={c.openIn} />}
                  </button>
                ))}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-1">
              {speech.supported && (
                <button
                  type="button"
                  onClick={() => (speaking ? speech.cancel() : speech.speak(message.content, message.id))}
                  className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-muted transition hover:bg-surface-2 hover:text-ink"
                >
                  {speaking ? <Square size={11} /> : <Volume2 size={12} />}
                  {speaking ? c.stopSpeak : c.speak}
                </button>
              )}
              <button
                type="button"
                onClick={() => setOpen((value) => !value)}
                aria-expanded={open}
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-muted transition hover:bg-surface-2 hover:text-ink"
              >
                <ChevronDown size={12} className={cn("transition", open && "rotate-180")} />
                {c.how}
              </button>
            </div>
            {open && <Analysis meta={meta} c={c} lang={lang} />}
          </>
        )}
      </div>
    </div>
  );
}

export default function Chatbot() {
  const { lang } = usePreferences();
  const c = COPY[lang];
  const navigate = useNavigate();
  const location = useLocation();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [speakingId, setSpeakingId] = useState(null);
  const chatBoxRef = useRef(null);
  const nextId = useRef(0);
  const lastBody = useRef(null);
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const askedFromRoute = useRef(false);

  const tts = useSpeechSynthesis();
  const stt = useSpeechRecognition({ onFinal: (text) => setInput(text) });
  const speech = {
    ...tts,
    speakingId,
    speak: (text, id) => {
      setSpeakingId(id);
      tts.speak(text);
    },
    cancel: () => {
      setSpeakingId(null);
      tts.cancel();
    },
  };

  useEffect(() => {
    const element = chatBoxRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, loading]);

  const reply = useCallback(
    async (body) => {
      lastBody.current = body;
      setLoading(true);
      setError(null);
      try {
        const data = await chatReply(body);
        setSessionId(data.session_id);
        const id = `a${nextId.current++}`;
        setMessages((current) => [...current, { id, role: "assistant", content: data.reply_hi, meta: data }]);
        if (autoSpeak) {
          setSpeakingId(id);
          tts.speak(data.reply_hi);
        }
      } catch (cause) {
        setError(cause);
      } finally {
        setLoading(false);
      }
    },
    [autoSpeak, tts],
  );

  const send = useCallback(
    (raw) => {
      const text = raw.trim();
      if (!text || loading) return;
      // The backend keeps no session state: the last turns travel with each request so it can resolve
      // "and its price?" to the crop mentioned earlier.
      const history = messagesRef.current
        .map((message) => ({ role: message.role, content: message.content }))
        .slice(-20);
      setMessages((current) => [...current, { id: `u${nextId.current++}`, role: "user", content: text }]);
      setInput("");
      reply({ message: text, session_id: sessionId, history });
    },
    [loading, reply, sessionId],
  );

  // The Mandi / Schemes pages hand a question over via router state ("ask the chatbot about this").
  useEffect(() => {
    const ask = location.state?.ask;
    if (!ask || askedFromRoute.current) return;
    askedFromRoute.current = true;
    navigate(location.pathname, { replace: true, state: null });
    send(ask);
  }, [location, navigate, send]);

  const onFollowUp = (followUp) => {
    if (followUp.action === "ask") {
      send(followUp.text);
      return;
    }
    navigate(`/services?tab=${SERVICES_TABS[followUp.action]}`, { state: followUp.params });
  };

  const toggleAutoSpeak = (enabled) => {
    setAutoSpeak(enabled);
    if (!enabled) speech.cancel();
  };

  const newChat = () => {
    speech.cancel();
    setMessages([]);
    setSessionId(null);
    setError(null);
    setInput("");
  };

  const onKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  };

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        mock={messages.some((m) => m.meta?.mock)}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={newChat} disabled={loading}>
            {c.clear}
          </Button>
        }
      />

      {error && (
        <ErrorBanner error={error} title={c.error} onRetry={() => lastBody.current && reply(lastBody.current)} className="mb-5" />
      )}

      <Card title={c.chat} description={c.chatDesc} bodyClassName="p-0">
        <div ref={chatBoxRef} className="max-h-[620px] min-h-[420px] space-y-5 overflow-y-auto px-4 py-5 md:px-6">
          <div className="flex gap-3">
            <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
              <Bot size={16} />
            </span>
            <div className="space-y-3">
              <p className="inline-block rounded-2xl rounded-bl-md border border-line bg-surface-2/60 px-4 py-3 text-sm leading-relaxed text-ink">
                {c.greeting}
              </p>
              {messages.length === 0 && (
                <div className="space-y-2">
                  <button
                    type="button"
                    onClick={() => send(DEMO_QUERY)}
                    disabled={loading}
                    className="flex items-center gap-2 rounded-xl border border-brand-300 bg-brand-50 px-3 py-2 text-left text-sm font-medium text-brand-900 transition hover:bg-brand-100 disabled:opacity-50 dark:border-brand-700 dark:bg-brand-950/40 dark:text-brand-100"
                  >
                    <Badge tone="brand">{c.demo}</Badge>
                    {DEMO_QUERY}
                  </button>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="mr-1 text-[10px] font-bold uppercase tracking-wide text-muted">{c.samples}</span>
                    {SAMPLES.map((sample) => (
                      <button key={sample} type="button" onClick={() => send(sample)} disabled={loading} className={CHIP}>
                        {sample}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {messages.map((message) =>
            message.role === "user" ? (
              <div key={message.id} className="flex justify-end gap-3">
                <p className="inline-block max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-brand-600 px-4 py-3 text-left text-sm leading-relaxed text-white">
                  {message.content}
                </p>
                <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-earth-100 text-earth-700 dark:bg-earth-950/60 dark:text-earth-300">
                  <User size={15} />
                </span>
              </div>
            ) : (
              <AssistantMessage
                key={message.id}
                message={message}
                c={c}
                lang={lang}
                loading={loading}
                onFollowUp={onFollowUp}
                speech={speech}
              />
            ),
          )}

          {loading && (
            <div className="flex items-center gap-3">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
                <Bot size={16} />
              </span>
              <TypingDots label={c.typing} />
            </div>
          )}
        </div>

        <div className="space-y-3 border-t border-line p-4">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              send(input);
            }}
            className="flex items-end gap-2"
          >
            <textarea
              value={stt.listening ? stt.interim || input : input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={onKeyDown}
              readOnly={stt.listening}
              rows={2}
              lang="hi"
              placeholder={stt.listening ? c.micListening : c.placeholder}
              className="input-base min-h-[52px] flex-1 resize-none py-2.5"
            />
            <Button
              variant={stt.listening ? "primary" : "secondary"}
              icon={stt.supported ? (stt.listening ? Square : Mic) : MicOff}
              onClick={stt.listening ? stt.stop : stt.start}
              disabled={!stt.supported || loading}
              title={stt.supported ? (stt.listening ? c.micStop : c.mic) : c.micUnsupported}
              aria-label={stt.listening ? c.micStop : c.mic}
              className={cn("h-[52px] shrink-0 px-3.5", stt.listening && "animate-pulse")}
            />
            <Button type="submit" icon={Send} disabled={loading || stt.listening || !input.trim()} className="h-[52px] shrink-0">
              {loading ? c.sending : c.send}
            </Button>
          </form>

          {stt.error && (
            <p className="text-xs text-red-700 dark:text-red-300">
              {c.micError}: {stt.error}
            </p>
          )}
          {!stt.supported && <p className="text-xs text-muted">{c.micUnsupported}</p>}

          <div className="grid gap-3 md:grid-cols-2">
            {tts.supported && (
              <Toggle checked={autoSpeak} onChange={toggleAutoSpeak} label={c.autoSpeak} description={tts.hasVoice ? c.autoSpeakDesc : c.noVoice} />
            )}
            <p className="flex items-start gap-1.5 text-[11px] leading-relaxed text-muted">
              <CornerDownLeft size={11} className="mt-0.5 shrink-0" />
              <span>{c.micNote}</span>
            </p>
          </div>
        </div>
      </Card>
    </>
  );
}
