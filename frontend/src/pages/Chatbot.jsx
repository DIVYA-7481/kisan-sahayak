import { useEffect, useRef, useState } from "react";
import {
  Bot,
  CornerDownLeft,
  RefreshCw,
  Send,
  ShieldCheck,
  User,
} from "lucide-react";
import { chatReply } from "../api/client";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { formatDecimal, formatPercent } from "../lib/format.js";
import { cn } from "../lib/cn.js";
import { getPage } from "../config/pages.js";
import PageHeader from "../components/PageHeader.jsx";
import Card from "../components/Card.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Loader, { Spinner } from "../components/Loader.jsx";
import Button from "../components/Button.jsx";
import Badge from "../components/Badge.jsx";
import SourceBadge from "../components/SourceBadge.jsx";

const PAGE = getPage("chat");

const COPY = {
  hi: {
    title: "चैटबॉट",
    subtitle: "पूरा कृषि सलाह pipeline एक साथ देखें: इरादा → NER → रिट्रीवल → उत्तर, स्रोत, follow-up और trace।",
    chat: "बातचीत",
    chatDesc: "हिन्दी में खेती से जुड़ा सवाल पूछें; जवाब स्रोतों के साथ आएगा।",
    placeholder: "अपना सवाल लिखें… (Shift+Enter से नई पंक्ति)",
    send: "भेजें",
    sending: "भेजा जा रहा है…",
    samples: "नमूना सवाल",
    you: "आप",
    assistant: "किसान सहायक",
    session: "सत्र",
    messages: "संदेश",
    latest: "अंतिम उत्तर का विश्लेषण",
    latestDesc: "इरादा, इकाइयाँ, स्रोत, रिट्रीवल और pipeline trace।",
    intent: "इरादा",
    confidence: "विश्वास",
    entities: "इकाइयाँ",
    noEntities: "कोई इकाई नहीं",
    sources: "स्रोत",
    noSources: "इस उत्तर में कोई बाहरी स्रोत नहीं।",
    retrieved: "रिट्रीव किए गए दस्तावेज़",
    noRetrieved: "कोई दस्तावेज़ नहीं।",
    trace: "pipeline trace",
    followUps: "आगे पूछ सकते हैं",
    disclaimer: "सुरक्षा सूचना",
    emptySide: "पहला उत्तर आने पर यहाँ विश्लेषण दिखेगा।",
    clear: "नई बातचीत",
    latency: "लेटेंसी",
    step: "चरण",
    summary: "सारांश",
    typing: "किसान सहायक लिख रहा है…",
    error: "उत्तर नहीं मिला",
    mockNote: "यह नमूना chatbot है; सभी उत्तर FastAPI mock pipeline से आ रहे हैं।",
    initialMessage: "नमस्ते",
    intentLabels: {
      disease: "रोग",
      price: "मंडी भाव",
      scheme: "योजना",
      weather: "मौसम",
      general: "सामान्य",
    },
  },
  en: {
    title: "Chatbot",
    subtitle: "Watch the whole advisory pipeline at once: intent → NER → retrieval → answer, sources, follow-ups and trace.",
    chat: "Conversation",
    chatDesc: "Ask an agriculture question in Hindi; the reply arrives with sources.",
    placeholder: "Type your question… (Shift+Enter for a new line)",
    send: "Send",
    sending: "Sending…",
    samples: "Sample questions",
    you: "You",
    assistant: "Kisan Sahayak",
    session: "Session",
    messages: "Messages",
    latest: "Latest answer analysis",
    latestDesc: "Intent, entities, sources, retrieval and pipeline trace.",
    intent: "Intent",
    confidence: "Confidence",
    entities: "Entities",
    noEntities: "No entities",
    sources: "Sources",
    noSources: "This answer cites no external source.",
    retrieved: "Retrieved documents",
    noRetrieved: "No documents.",
    trace: "Pipeline trace",
    followUps: "You can ask next",
    disclaimer: "Safety note",
    emptySide: "Analysis appears here after the first answer.",
    clear: "New chat",
    latency: "Latency",
    step: "Step",
    summary: "Summary",
    typing: "Kisan Sahayak is typing…",
    error: "Could not get a reply",
    mockNote: "This is a sample chatbot; every answer comes from the FastAPI mock pipeline.",
    initialMessage: "नमस्ते",
    intentLabels: {
      disease: "Disease",
      price: "Mandi price",
      scheme: "Scheme",
      weather: "Weather",
      general: "General",
    },
  },
};

const SAMPLES = [
  "गेहूं में पीला रतुआ रोग का इलाज क्या है?",
  "आज मंडी में गेहूं का भाव बताइए",
  "पीएम-किसान योजना के लिए कैसे आवेदन करें?",
  "शीतलहर से फसल कैसे बचाएँ?",
];

const INTENT_TONES = {
  disease: "red",
  price: "harvest",
  scheme: "brand",
  weather: "sky",
  general: "neutral",
};

export default function Chatbot() {
  const { lang, t } = usePreferences();
  const c = COPY[lang];
  const [messages, setMessages] = useState([{ id: "seed", role: "user", content: c.initialMessage }]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [lastBody, setLastBody] = useState(null);
  const chatBoxRef = useRef(null);
  const lastResponseRef = useRef(null);
  const { data, loading, error, execute } = useRequest(chatReply, {
    immediate: true,
    initialArgs: [{ message: c.initialMessage, session_id: null, history: [] }],
  });

  useEffect(() => {
    if (!data || lastResponseRef.current === data) return;
    lastResponseRef.current = data;
    setSessionId(data.session_id);
    setMessages((current) => [
      ...current,
      { id: `assistant-${current.length}`, role: "assistant", content: data.reply, meta: data },
    ]);
  }, [data]);

  useEffect(() => {
    const element = chatBoxRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, loading]);

  const send = (raw) => {
    const text = raw.trim();
    if (!text || loading) return;
    const history = messages
      .filter((message) => !message.local)
      .map((message) => ({ role: message.role, content: message.content }))
      .slice(-20);
    const body = { message: text, session_id: sessionId, history };
    setLastBody(body);
    setMessages((current) => [...current, { id: `user-${current.length}`, role: "user", content: text }]);
    setInput("");
    execute(body).catch(() => {});
  };

  const retry = () => {
    const body = lastBody ?? { message: c.initialMessage, session_id: null, history: [] };
    execute(body).catch(() => {});
  };

  const newChat = () => {
    setMessages([{ id: "seed", role: "user", content: c.initialMessage }]);
    setSessionId(null);
    setLastBody({ message: c.initialMessage, session_id: null, history: [] });
    execute({ message: c.initialMessage, session_id: null, history: [] }).catch(() => {});
  };

  const submit = (event) => {
    event.preventDefault();
    send(input);
  };

  const onKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  };

  const latest = [...messages].reverse().find((message) => message.meta)?.meta;
  const lastAssistant = latest;

  return (
    <>
      <PageHeader
        page={PAGE}
        title={c.title}
        subtitle={c.subtitle}
        actions={
          <Button variant="secondary" size="sm" icon={RefreshCw} onClick={newChat} disabled={loading}>
            {c.clear}
          </Button>
        }
      />

      {error && <ErrorBanner error={error} title={c.error} onRetry={retry} className="mb-5" />}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
        <Card
          title={c.chat}
          description={c.chatDesc}
          bodyClassName="p-0"
          actions={<Badge tone="harvest">{c.mockNote}</Badge>}
        >
          <div ref={chatBoxRef} className="max-h-[540px] min-h-[380px] space-y-4 overflow-y-auto px-4 py-5 md:px-5">
            {messages.map((message) => {
              const isUser = message.role === "user";
              return (
                <div key={message.id} className={cn("flex gap-3", isUser ? "justify-end" : "justify-start")}>
                  {!isUser && (
                    <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
                      <Bot size={16} />
                    </span>
                  )}
                  <div className={cn("max-w-[88%] space-y-2", isUser && "items-end text-right")}>
                    <div
                      className={cn(
                        "inline-block whitespace-pre-wrap rounded-2xl px-4 py-3 text-left text-sm leading-relaxed",
                        isUser
                          ? "rounded-br-md bg-brand-600 text-white"
                          : "rounded-bl-md border border-line bg-surface-2/60 text-ink",
                      )}
                    >
                      {message.content}
                    </div>
                    {!isUser && message.meta?.sources?.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {message.meta.sources.map((source, index) => (
                          <SourceBadge key={`${source.name}-${index}`} source={source} compact />
                        ))}
                      </div>
                    )}
                    {!isUser && message.meta?.follow_ups?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {message.meta.follow_ups.slice(0, 3).map((followUp) => (
                          <button
                            key={followUp}
                            type="button"
                            onClick={() => send(followUp)}
                            disabled={loading}
                            className="rounded-full border border-line bg-surface px-2.5 py-1 text-left text-[11px] text-muted transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 disabled:opacity-50 dark:hover:bg-brand-950/30 dark:hover:text-brand-200"
                          >
                            {followUp}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  {isUser && (
                    <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-earth-100 text-earth-700 dark:bg-earth-950/60 dark:text-earth-300">
                      <User size={15} />
                    </span>
                  )}
                </div>
              );
            })}

            {loading && (
              <div className="flex items-center gap-3 text-sm text-muted">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
                  <Bot size={16} />
                </span>
                <span className="inline-flex items-center gap-2 rounded-2xl rounded-bl-md border border-line bg-surface-2/60 px-4 py-3">
                  <Spinner size={14} />
                  {c.typing}
                </span>
              </div>
            )}
          </div>

          <div className="border-t border-line p-4">
            <div className="mb-3 flex flex-wrap gap-1.5">
              <span className="mr-1 self-center text-[10px] font-bold uppercase tracking-wide text-muted">
                {c.samples}
              </span>
              {SAMPLES.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => send(sample)}
                  disabled={loading}
                  className="rounded-full border border-line bg-surface px-2.5 py-1 text-[11px] text-muted transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 disabled:opacity-50 dark:hover:bg-brand-950/30 dark:hover:text-brand-200"
                >
                  {sample}
                </button>
              ))}
            </div>
            <form onSubmit={submit} className="flex items-end gap-2">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={onKeyDown}
                rows={2}
                placeholder={c.placeholder}
                className="input-base min-h-[52px] flex-1 resize-none py-2.5"
              />
              <Button type="submit" icon={Send} disabled={loading || !input.trim()} className="h-[52px] shrink-0">
                {loading ? c.sending : c.send}
              </Button>
            </form>
            <p className="mt-2 flex items-center gap-1 text-[11px] text-muted">
              <CornerDownLeft size={11} />
              Enter · Shift+Enter
            </p>
          </div>
        </Card>

        <div className="space-y-5">
          <Card title={c.session}>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                <p className="muted-label">{c.session}</p>
                <p className="mt-1 truncate font-mono text-xs font-semibold text-ink">{sessionId ?? "—"}</p>
              </div>
              <div className="rounded-xl border border-line bg-surface-2/40 p-3">
                <p className="muted-label">{c.messages}</p>
                <p className="mt-1 text-sm font-semibold tabular-nums text-ink">
                  {messages.filter((message) => !message.local).length}
                </p>
              </div>
              <div className="col-span-2 rounded-xl border border-line bg-surface-2/40 p-3">
                <p className="muted-label">{c.intent}</p>
                {lastAssistant ? (
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <Badge tone={INTENT_TONES[lastAssistant.intent] ?? "neutral"}>
                      {c.intentLabels[lastAssistant.intent] ?? lastAssistant.intent}
                    </Badge>
                    <span className="text-xs text-muted">
                      {c.confidence} · {formatPercent(lastAssistant.intent_confidence, 1, lang)}
                    </span>
                  </div>
                ) : (
                  <p className="mt-1 text-xs text-muted">{c.emptySide}</p>
                )}
              </div>
            </div>
          </Card>

          <Card title={c.latest} description={c.latestDesc}>
            {lastAssistant ? (
              <div className="space-y-4">
                <div>
                  <p className="muted-label mb-1.5">{c.entities}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {lastAssistant.entities.length ? (
                      lastAssistant.entities.map((entity, index) => (
                        <span key={`${entity.start}-${index}`} className="chip">
                          {entity.text}
                          <span className="text-[9px] font-bold uppercase text-brand-700 dark:text-brand-300">
                            {entity.label}
                          </span>
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-muted">{c.noEntities}</span>
                    )}
                  </div>
                </div>

                <div>
                  <p className="muted-label mb-1.5">{c.sources}</p>
                  <div className="space-y-1.5">
                    {lastAssistant.sources.length ? (
                      lastAssistant.sources.map((source, index) => (
                        <SourceBadge key={`${source.name}-${index}`} source={source} />
                      ))
                    ) : (
                      <p className="text-xs text-muted">{c.noSources}</p>
                    )}
                  </div>
                </div>

                <div>
                  <p className="muted-label mb-1.5">{c.retrieved}</p>
                  <div className="space-y-1.5">
                    {lastAssistant.retrieved.length ? (
                      lastAssistant.retrieved.map((hit) => (
                        <div
                          key={hit.doc_id}
                          className="flex items-start justify-between gap-2 rounded-lg border border-line bg-surface-2/40 px-2.5 py-2 text-xs"
                        >
                          <span className="min-w-0">
                            <span className="block truncate font-medium text-ink">{hit.title}</span>
                            <span className="font-mono text-[10px] text-muted">
                              {hit.doc_id} · {hit.category}
                            </span>
                          </span>
                          <span className="shrink-0 font-mono text-[10px] font-semibold text-brand-700 dark:text-brand-300">
                            {formatDecimal(hit.score, 3, lang)}
                          </span>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-muted">{c.noRetrieved}</p>
                    )}
                  </div>
                </div>

                <div>
                  <p className="muted-label mb-1.5">{c.trace}</p>
                  <ol className="space-y-1.5">
                    {lastAssistant.trace.map((step) => (
                      <li key={step.step} className="flex items-start justify-between gap-2 text-xs">
                        <span className="min-w-0">
                          <span className="font-semibold text-ink">{step.step}</span>
                          <span className="block text-[11px] text-muted">{step.summary}</span>
                        </span>
                        <span className="shrink-0 font-mono text-[10px] text-muted">
                          {formatDecimal(step.latency_ms, 1, lang)} ms
                        </span>
                      </li>
                    ))}
                  </ol>
                </div>

                <div className="rounded-xl border border-harvest-200 bg-harvest-50/70 p-3 text-xs text-harvest-900 dark:border-harvest-800/60 dark:bg-harvest-950/30 dark:text-harvest-100">
                  <p className="flex items-center gap-1.5 font-semibold">
                    <ShieldCheck size={13} />
                    {c.disclaimer}
                  </p>
                  <p className="mt-1 leading-relaxed opacity-90">{lastAssistant.disclaimer}</p>
                </div>
              </div>
            ) : loading ? (
              <Loader label={c.typing} compact />
            ) : (
              <p className="text-sm text-muted">{c.emptySide}</p>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
