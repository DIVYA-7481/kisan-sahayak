import { useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  Eraser,
  Keyboard,
  Save,
  SkipForward,
  Trash2,
  Undo2,
  Upload,
  Wand2,
  X,
} from "lucide-react";
import { nerSaveAnnotations, nerSentences } from "../../api/client";
import { useRequest } from "../../hooks/useRequest.js";
import { cn } from "../../lib/cn.js";
import { formatNumber } from "../../lib/format.js";
import Card from "../../components/Card.jsx";
import Button from "../../components/Button.jsx";
import Badge from "../../components/Badge.jsx";
import ErrorBanner from "../../components/ErrorBanner.jsx";
import Loader from "../../components/Loader.jsx";
import EmptyState from "../../components/EmptyState.jsx";
import { ENTITY_LABELS, LABEL_DOT, LABEL_STYLES, labelName } from "./labels.js";

const DRAFT_KEY = "kisan.ner.drafts";
const TARGET_MIN = 300;
const TARGET_MAX = 500;

const COPY = {
  hi: {
    progress: "एनोटेशन प्रगति",
    progressDesc: (min, max) => `लक्ष्य ${min}–${max} समीक्षित वाक्य। ड्राफ़्ट ब्राउज़र में रहते हैं; सहेजने पर BIO और CoNLL फ़ाइलें बनती हैं।`,
    reviewed: "समीक्षित",
    corpusSmall: (n) => `कॉर्पस में अभी केवल ${n} वाक्य हैं; लक्ष्य तक पहुँचने के लिए और पाठ जोड़कर कॉर्पस फिर बनाएँ।`,
    save: "सर्वर पर सहेजें",
    saving: "सहेजा जा रहा है…",
    saved: (n, total) => `${n} वाक्य सहेजे गए · कुल ${total}`,
    nothingToSave: "सहेजने के लिए कोई नया समीक्षित वाक्य नहीं",
    unsaved: (n) => `${n} असहेजे बदलाव`,
    export: "JSON निर्यात",
    import: "JSON आयात",
    imported: (n, skipped) => `${n} एनोटेशन आयात हुए${skipped ? `, ${skipped} छोड़े गए` : ""}। सर्वर पर सहेजना न भूलें।`,
    importError: "फ़ाइल पढ़ी नहीं जा सकी: मान्य JSON एनोटेशन सूची चाहिए।",
    sentence: "वाक्य",
    of: "में से",
    done: "समीक्षित",
    pending: "समीक्षा बाकी",
    selectHint: "टोकन पर माउस खींचकर चुनें, फिर लेबल चुनें या 1–8 दबाएँ।",
    labels: "लेबल",
    undo: "पूर्ववत",
    prefill: "Gazetteer सुझाव",
    clear: "सब हटाएँ",
    remove: "चयन हटाएँ",
    accept: "स्वीकारें और आगे",
    prev: "पिछला",
    next: "अगला",
    nextPending: "अगला बाकी",
    entities: "इस वाक्य की इकाइयाँ",
    noEntities: "कोई इकाई नहीं। यदि वाक्य में कुछ नहीं है तो भी ‘स्वीकारें’ दबाएँ।",
    shortcuts: "कीबोर्ड शॉर्टकट",
    keys: [
      ["1–8", "चयन पर लेबल लगाएँ"],
      ["Delete", "चयनित इकाई हटाएँ"],
      ["Enter", "स्वीकारें और अगला"],
      ["← / →", "पिछला / अगला वाक्य"],
      ["G", "gazetteer सुझाव भरें"],
      ["Ctrl+Z", "पूर्ववत"],
      ["Ctrl+S", "सर्वर पर सहेजें"],
      ["Esc", "चयन हटाएँ"],
    ],
    loading: "कॉर्पस वाक्य लोड हो रहे हैं…",
    error: "वाक्य लोड नहीं हुए",
    saveError: "सहेजना विफल",
    empty: "कोई वाक्य नहीं",
    emptyDesc: "पहले `python -m scripts.corpus build` चलाएँ।",
    files: "फ़ाइलें",
  },
  en: {
    progress: "Annotation progress",
    progressDesc: (min, max) => `Target ${min}–${max} reviewed sentences. Drafts stay in this browser; saving writes BIO and CoNLL files.`,
    reviewed: "reviewed",
    corpusSmall: (n) => `The corpus has only ${n} sentences so far; add text and rebuild the corpus to reach the target.`,
    save: "Save to server",
    saving: "Saving…",
    saved: (n, total) => `Saved ${n} sentence(s) · ${total} in total`,
    nothingToSave: "No new reviewed sentences to save",
    unsaved: (n) => `${n} unsaved change(s)`,
    export: "Export JSON",
    import: "Import JSON",
    imported: (n, skipped) => `Imported ${n} annotation(s)${skipped ? `, skipped ${skipped}` : ""}. Remember to save to the server.`,
    importError: "Could not read the file: expected a JSON list of annotations.",
    sentence: "Sentence",
    of: "of",
    done: "Reviewed",
    pending: "Not reviewed",
    selectHint: "Drag across tokens to select, then pick a label or press 1–8.",
    labels: "Labels",
    undo: "Undo",
    prefill: "Gazetteer suggestions",
    clear: "Clear all",
    remove: "Remove selected",
    accept: "Accept & next",
    prev: "Previous",
    next: "Next",
    nextPending: "Next unreviewed",
    entities: "Entities in this sentence",
    noEntities: "No entities. Press Accept even when a sentence has nothing to tag.",
    shortcuts: "Keyboard shortcuts",
    keys: [
      ["1–8", "Tag the selection"],
      ["Delete", "Remove the selected entity"],
      ["Enter", "Accept and go to next"],
      ["← / →", "Previous / next sentence"],
      ["G", "Fill gazetteer suggestions"],
      ["Ctrl+Z", "Undo"],
      ["Ctrl+S", "Save to server"],
      ["Esc", "Clear selection"],
    ],
    loading: "Loading corpus sentences…",
    error: "Could not load sentences",
    saveError: "Save failed",
    empty: "No sentences",
    emptyDesc: "Run `python -m scripts.corpus build` first.",
    files: "Files",
  },
};

function loadDrafts() {
  try {
    return JSON.parse(localStorage.getItem(DRAFT_KEY)) || {};
  } catch {
    return {};
  }
}

const byStart = (a, b) => a.start - b.start;

export default function AnnotationTool({ lang }) {
  const c = COPY[lang];
  const { data, loading, error, execute } = useRequest(nerSentences, { immediate: true, initialArgs: [{ limit: 1000 }] });
  const sentences = data?.sentences ?? [];
  const [drafts, setDrafts] = useState(loadDrafts);
  const [index, setIndex] = useState(0);
  const [selection, setSelection] = useState(null);
  const [undoStack, setUndoStack] = useState([]);
  const [status, setStatus] = useState(null);
  const [saving, setSaving] = useState(false);
  const dragging = useRef(false);
  const fileInput = useRef(null);

  // Server annotations seed the drafts, but never overwrite unsaved local edits.
  useEffect(() => {
    if (!data) return;
    setDrafts((current) => {
      const next = { ...current };
      for (const sentence of data.sentences) {
        if (sentence.annotation && !current[sentence.id]?.dirty) {
          next[sentence.id] = {
            id: sentence.id,
            text: sentence.text,
            doc_id: sentence.doc_id,
            spans: sentence.annotation.spans,
            done: true,
            dirty: false,
          };
        }
      }
      return next;
    });
  }, [data]);

  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify(drafts));
  }, [drafts]);

  useEffect(() => {
    const stop = () => {
      dragging.current = false;
    };
    window.addEventListener("mouseup", stop);
    return () => window.removeEventListener("mouseup", stop);
  }, []);

  const current = sentences[index];
  const draft = current ? drafts[current.id] : null;
  const spans = draft?.spans ?? [];
  const tokens = current?.tokens ?? [];

  const tokenInfo = useMemo(() => {
    const info = tokens.map(() => null);
    spans.forEach((span, spanIndex) => {
      tokens.forEach((token, i) => {
        if (token.start >= span.start && token.end <= span.end) {
          info[i] = { label: span.label, first: token.start === span.start, spanIndex };
        }
      });
    });
    return info;
  }, [tokens, spans]);

  const range = selection ? [Math.min(selection.anchor, selection.focus), Math.max(selection.anchor, selection.focus)] : null;
  const doneCount = Object.values(drafts).filter((item) => item.done).length;
  const dirtyCount = Object.values(drafts).filter((item) => item.done && item.dirty).length;

  const writeDraft = (sentence, patch) => {
    setUndoStack((stack) => [...stack.slice(-99), { id: sentence.id, index, previous: drafts[sentence.id] ?? null }]);
    setDrafts((all) => ({
      ...all,
      [sentence.id]: {
        id: sentence.id,
        text: sentence.text,
        doc_id: sentence.doc_id,
        spans: all[sentence.id]?.spans ?? [],
        done: all[sentence.id]?.done ?? false,
        ...patch,
        dirty: true,
      },
    }));
  };

  const go = (target) => {
    setSelection(null);
    setIndex(Math.min(Math.max(target, 0), Math.max(sentences.length - 1, 0)));
  };

  const applyLabel = (label) => {
    if (!current || !range) return;
    const start = tokens[range[0]].start;
    const end = tokens[range[1]].end;
    const kept = spans.filter((span) => span.end <= start || span.start >= end);
    writeDraft(current, { spans: [...kept, { start, end, label }].sort(byStart) });
    setSelection(null);
  };

  const removeSelected = () => {
    if (!current || !range) return;
    const start = tokens[range[0]].start;
    const end = tokens[range[1]].end;
    writeDraft(current, { spans: spans.filter((span) => span.end <= start || span.start >= end) });
    setSelection(null);
  };

  const removeSpan = (spanIndex) => {
    if (!current) return;
    writeDraft(current, { spans: spans.filter((_, i) => i !== spanIndex) });
  };

  const prefill = () => current && writeDraft(current, { spans: [...current.suggestions].sort(byStart) });
  const clearAll = () => current && writeDraft(current, { spans: [] });

  const accept = () => {
    if (!current) return;
    writeDraft(current, { done: true });
    go(index + 1);
  };

  const nextPending = () => {
    const found = sentences.findIndex((sentence, i) => i > index && !drafts[sentence.id]?.done);
    const wrapped = found === -1 ? sentences.findIndex((sentence) => !drafts[sentence.id]?.done) : found;
    if (wrapped !== -1) go(wrapped);
  };

  const undo = () => {
    const last = undoStack[undoStack.length - 1];
    if (!last) return;
    setUndoStack((stack) => stack.slice(0, -1));
    setDrafts((all) => {
      const next = { ...all };
      if (last.previous) next[last.id] = last.previous;
      else delete next[last.id];
      return next;
    });
    go(last.index);
  };

  const save = async () => {
    const items = Object.values(drafts).filter((item) => item.done && item.dirty);
    if (!items.length) {
      setStatus({ tone: "neutral", text: c.nothingToSave });
      return;
    }
    setSaving(true);
    try {
      const result = await nerSaveAnnotations({
        annotations: items.map(({ id, text, doc_id, spans: itemSpans }) => ({ id, text, doc_id, spans: itemSpans })),
      });
      const savedIds = new Set(items.map((item) => item.id));
      setDrafts((all) =>
        Object.fromEntries(
          Object.entries(all).map(([id, item]) => [id, savedIds.has(id) ? { ...item, dirty: false } : item]),
        ),
      );
      setStatus({ tone: "brand", text: c.saved(result.saved, result.total), files: result.files });
    } catch (cause) {
      setStatus({ tone: "red", error: cause });
    } finally {
      setSaving(false);
    }
  };

  const exportJson = () => {
    const annotations = Object.values(drafts)
      .filter((item) => item.done)
      .map(({ id, text, doc_id, spans: itemSpans }) => ({ id, text, doc_id, spans: itemSpans }));
    const blob = new Blob([JSON.stringify({ format: "kisan-ner-v1", exported_at: new Date().toISOString(), annotations }, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `kisan-ner-annotations-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const importJson = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      const list = Array.isArray(parsed) ? parsed : parsed.annotations;
      if (!Array.isArray(list)) throw new Error("no list");
      let skipped = 0;
      const imported = {};
      for (const item of list) {
        const valid =
          item && typeof item.id === "string" && typeof item.text === "string" && Array.isArray(item.spans) &&
          item.spans.every((s) => Number.isInteger(s.start) && Number.isInteger(s.end) && ENTITY_LABELS.some((l) => l.value === s.label));
        if (!valid) {
          skipped += 1;
          continue;
        }
        imported[item.id] = { id: item.id, text: item.text, doc_id: item.doc_id ?? null, spans: [...item.spans].sort(byStart), done: true, dirty: true };
      }
      setDrafts((all) => ({ ...all, ...imported }));
      setStatus({ tone: "brand", text: c.imported(Object.keys(imported).length, skipped) });
    } catch {
      setStatus({ tone: "red", text: c.importError });
    }
  };

  const keyHandler = useRef(null);
  keyHandler.current = (event) => {
    const tag = event.target?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.key.toLowerCase() === "z") {
      event.preventDefault();
      undo();
    } else if (mod && event.key.toLowerCase() === "s") {
      event.preventDefault();
      save();
    } else if (mod) {
      return;
    } else if (/^[1-8]$/.test(event.key)) {
      applyLabel(ENTITY_LABELS[Number(event.key) - 1].value);
    } else if (event.key === "Delete" || event.key === "Backspace") {
      event.preventDefault();
      removeSelected();
    } else if (event.key === "Enter") {
      event.preventDefault();
      accept();
    } else if (event.key === "ArrowRight") {
      go(index + 1);
    } else if (event.key === "ArrowLeft") {
      go(index - 1);
    } else if (event.key.toLowerCase() === "g") {
      prefill();
    } else if (event.key === "Escape") {
      setSelection(null);
    }
  };

  useEffect(() => {
    const listener = (event) => keyHandler.current?.(event);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  const onTokenMouseUp = (i) => {
    // A plain click on a tagged token selects the whole entity, so 1-8 relabels it and Delete removes it.
    if (selection && selection.anchor === selection.focus && selection.anchor === i && tokenInfo[i]) {
      const span = spans[tokenInfo[i].spanIndex];
      const first = tokens.findIndex((token) => token.start === span.start);
      const last = tokens.findIndex((token) => token.end === span.end);
      setSelection({ anchor: first, focus: last });
    }
  };

  if (loading && !data) return <Loader label={c.loading} />;
  if (error) return <ErrorBanner error={error} title={c.error} onRetry={() => execute({ limit: 1000 }).catch(() => {})} />;
  if (!sentences.length) return <EmptyState title={c.empty} description={c.emptyDesc} />;

  const progressPct = Math.min(100, (doneCount / TARGET_MAX) * 100);

  return (
    <div className="space-y-5">
      <Card title={c.progress} description={c.progressDesc(TARGET_MIN, TARGET_MAX)}>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="min-w-[16rem] flex-1">
            <p className="font-display text-2xl font-bold tabular-nums text-ink">
              {formatNumber(doneCount, lang)}
              <span className="text-base font-medium text-muted"> / {TARGET_MIN}–{TARGET_MAX} {c.reviewed}</span>
            </p>
            <div className="relative mt-2 h-2.5 overflow-hidden rounded-full bg-surface-2">
              <span
                className={cn("block h-full rounded-full", doneCount >= TARGET_MIN ? "bg-brand-500" : "bg-harvest-400")}
                style={{ width: `${progressPct}%` }}
              />
              <span className="absolute inset-y-0 w-0.5 bg-ink/40" style={{ left: `${(TARGET_MIN / TARGET_MAX) * 100}%` }} />
            </div>
            {sentences.length < TARGET_MIN && <p className="mt-2 text-xs text-muted">{c.corpusSmall(formatNumber(sentences.length, lang))}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {dirtyCount > 0 && <Badge tone="harvest" dot>{c.unsaved(dirtyCount)}</Badge>}
            <Button icon={Save} onClick={save} disabled={saving}>
              {saving ? c.saving : c.save}
            </Button>
            <Button variant="secondary" icon={Download} onClick={exportJson} disabled={!doneCount}>
              {c.export}
            </Button>
            <Button variant="secondary" icon={Upload} onClick={() => fileInput.current?.click()}>
              {c.import}
            </Button>
            <input ref={fileInput} type="file" accept=".json,application/json" className="hidden" onChange={importJson} />
          </div>
        </div>
        {status?.error && <ErrorBanner error={status.error} title={c.saveError} className="mt-4" compact />}
        {status?.text && (
          <div className="mt-4 text-xs">
            <Badge tone={status.tone}>{status.text}</Badge>
            {status.files && (
              <p className="mt-2 break-all font-mono text-[11px] text-muted">
                {c.files}: {Object.values(status.files).join(" · ")}
              </p>
            )}
          </div>
        )}
      </Card>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_17rem]">
        <Card
          title={`${c.sentence} ${formatNumber(index + 1, lang)} ${c.of} ${formatNumber(sentences.length, lang)}`}
          description={`${current.id}${current.source ? ` · ${current.source}` : ""}`}
          actions={
            <Badge tone={draft?.done ? "brand" : "neutral"} dot>
              {draft?.done ? c.done : c.pending}
            </Badge>
          }
        >
          <p className="mb-3 text-xs text-muted">{c.selectHint}</p>
          <div className="select-none rounded-xl border border-line bg-surface-2/30 p-4 text-[17px] leading-[2.6rem] text-ink">
            {tokens.map((token, i) => {
              const info = tokenInfo[i];
              const selected = range && i >= range[0] && i <= range[1];
              const gap = current.text.slice(i === 0 ? 0 : tokens[i - 1].end, token.start);
              return (
                <span key={`${token.start}-${i}`}>
                  {gap}
                  <span
                    role="button"
                    tabIndex={-1}
                    onMouseDown={(event) => {
                      event.preventDefault();
                      dragging.current = true;
                      setSelection({ anchor: i, focus: i });
                    }}
                    onMouseEnter={() => dragging.current && setSelection((s) => (s ? { ...s, focus: i } : s))}
                    onMouseUp={() => onTokenMouseUp(i)}
                    className={cn(
                      "relative cursor-pointer rounded-md border px-1 py-0.5 transition-colors",
                      info ? LABEL_STYLES[info.label] : "border-transparent hover:bg-surface-2",
                      selected && "ring-2 ring-brand-500 ring-offset-1 ring-offset-surface",
                    )}
                  >
                    {token.text}
                    {info?.first && (
                      <span className="pointer-events-none absolute -top-3 left-0 rounded bg-surface px-1 text-[9px] font-bold leading-4 opacity-90 shadow-sm">
                        {info.label}
                      </span>
                    )}
                  </span>
                </span>
              );
            })}
          </div>

          <div className="mt-4">
            <p className="muted-label mb-2">{c.labels}</p>
            <div className="flex flex-wrap gap-2">
              {ENTITY_LABELS.map((label) => (
                <button
                  key={label.value}
                  type="button"
                  onClick={() => applyLabel(label.value)}
                  disabled={!range}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-45",
                    LABEL_STYLES[label.value],
                  )}
                >
                  <kbd className="rounded bg-surface/80 px-1 font-mono text-[10px]">{label.key}</kbd>
                  {label.value}
                  <span className="font-normal opacity-75">{label[lang]}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4">
            <Button variant="ghost" size="sm" icon={ChevronLeft} onClick={() => go(index - 1)} disabled={index === 0}>
              {c.prev}
            </Button>
            <Button variant="ghost" size="sm" icon={Undo2} onClick={undo} disabled={!undoStack.length}>
              {c.undo}
            </Button>
            <Button variant="ghost" size="sm" icon={Wand2} onClick={prefill} disabled={!current.suggestions.length}>
              {c.prefill} ({current.suggestions.length})
            </Button>
            <Button variant="ghost" size="sm" icon={Trash2} onClick={removeSelected} disabled={!range}>
              {c.remove}
            </Button>
            <Button variant="ghost" size="sm" icon={Eraser} onClick={clearAll} disabled={!spans.length}>
              {c.clear}
            </Button>
            <span className="ml-auto flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" icon={SkipForward} onClick={nextPending}>
                {c.nextPending}
              </Button>
              <Button variant="secondary" size="sm" icon={ChevronRight} onClick={() => go(index + 1)} disabled={index >= sentences.length - 1}>
                {c.next}
              </Button>
              <Button size="sm" icon={CheckCircle2} onClick={accept}>
                {c.accept}
              </Button>
            </span>
          </div>

          <div className="mt-4">
            <p className="muted-label mb-2">{c.entities}</p>
            {spans.length ? (
              <div className="flex flex-wrap gap-2">
                {spans.map((span, spanIndex) => (
                  <span
                    key={`${span.start}-${span.label}`}
                    className={cn("inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-xs", LABEL_STYLES[span.label])}
                  >
                    <span className={cn("h-1.5 w-1.5 rounded-full", LABEL_DOT[span.label])} />
                    <span className="font-medium">{current.text.slice(span.start, span.end)}</span>
                    <span className="opacity-70">{labelName(span.label, lang)}</span>
                    <button type="button" onClick={() => removeSpan(spanIndex)} className="opacity-60 hover:opacity-100" aria-label="remove">
                      <X size={12} />
                    </button>
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted">{c.noEntities}</p>
            )}
          </div>
        </Card>

        <Card title={c.shortcuts} actions={<Keyboard size={16} className="text-muted" />}>
          <dl className="space-y-2 text-xs">
            {c.keys.map(([key, description]) => (
              <div key={key} className="flex items-start justify-between gap-3">
                <dt>
                  <kbd className="rounded-md border border-line bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-ink">{key}</kbd>
                </dt>
                <dd className="text-right text-muted">{description}</dd>
              </div>
            ))}
          </dl>
        </Card>
      </div>
    </div>
  );
}
