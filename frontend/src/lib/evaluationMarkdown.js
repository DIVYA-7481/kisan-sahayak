const TASKS = {
  hi: {
    corpus: "कॉर्पस",
    embeddings: "एम्बेडिंग",
    lm: "भाषा मॉडल",
    ner: "NER",
    intent: "इरादा",
    retrieval: "रिट्रीवल",
  },
  en: {
    corpus: "Corpus",
    embeddings: "Embeddings",
    lm: "Language model",
    ner: "NER",
    intent: "Intent",
    retrieval: "Retrieval",
  },
};

const STATUS = {
  hi: { ok: "मापा गया", partial: "आंशिक", missing: "अनुपलब्ध", error: "त्रुटि" },
  en: { ok: "Measured", partial: "Partial", missing: "Missing", error: "Error" },
};

const TONE = {
  hi: { positive: "सकारात्मक", neutral: "तटस्थ", warning: "चेतावनी", critical: "गंभीर" },
  en: { positive: "Positive", neutral: "Neutral", warning: "Warning", critical: "Critical" },
};

const SEVERITY = {
  hi: { high: "उच्च", medium: "मध्यम", low: "कम" },
  en: { high: "High", medium: "Medium", low: "Low" },
};

const LIMITATION_CATEGORY = {
  hi: {
    wrong_advice: "गलत सलाह",
    data_bias: "डेटा पूर्वाग्रह",
    small_data: "छोटा डेटा",
    measurement: "मापन",
    coverage: "कवरेज",
    privacy: "निजता",
  },
  en: {
    wrong_advice: "Wrong advice",
    data_bias: "Data bias",
    small_data: "Small data",
    measurement: "Measurement",
    coverage: "Coverage",
    privacy: "Privacy",
  },
};

const EMBEDDING_STATUS = {
  hi: { pass: "पास", warn: "चेतावनी", fail: "विफल", skip: "छोड़ा" },
  en: { pass: "Pass", warn: "Warn", fail: "Fail", skip: "Skipped" },
};

function text(value) {
  if (value === null || value === undefined || value === "") return "—";
  return String(value).replace(/\|/g, "\\|").replace(/\s*\n\s*/g, " ");
}

function number(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat("en-IN").format(Number(value));
}

function decimal(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toFixed(digits);
}

function percent(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

function metricValue(metric, value = metric.value) {
  if (value === null || value === undefined) return "—";
  if (metric.unit === "ppl") return decimal(value, 1);
  if (metric.unit === "count") return number(value);
  if (metric.unit === "ms") return `${decimal(value, 1)} ms`;
  return percent(value, 1);
}

function table(headers, rows) {
  const lines = [
    `| ${headers.join(" | ")} |`,
    `| ${headers.map(() => "---").join(" | ")} |`,
  ];
  for (const row of rows) {
    lines.push(`| ${row.map(text).join(" | ")} |`);
  }
  return lines;
}

function bulletList(items) {
  return items.map((item) => `- ${text(item)}`);
}

function confusionTable(confusion, labels = {}) {
  if (!confusion?.labels?.length || !confusion.matrix?.length) return ["_No confusion matrix in this artifact._"];
  const header = ["Gold ↓ / predicted →", ...confusion.labels.map((label) => labels[label] ?? label), "Total"];
  const rows = confusion.labels.map((label, index) => {
    const row = confusion.matrix[index] ?? [];
    return [
      labels[label] ?? label,
      ...row,
      row.reduce((sum, value) => sum + Number(value || 0), 0),
    ];
  });
  return table(header, rows);
}

export function buildEvaluationMarkdown(data, lang = "en") {
  const hi = lang === "hi";
  const t = TASKS[hi ? "hi" : "en"];
  const status = STATUS[hi ? "hi" : "en"];
  const tone = TONE[hi ? "hi" : "en"];
  const severity = SEVERITY[hi ? "hi" : "en"];
  const limitationCategory = LIMITATION_CATEGORY[hi ? "hi" : "en"];
  const embeddingStatus = EMBEDDING_STATUS[hi ? "hi" : "en"];
  const lines = [];

  lines.push(`# ${hi ? "मूल्यांकन रिपोर्ट" : "Evaluation report"}`, "");
  lines.push(
    hi
      ? "यह रिपोर्ट हर मॉड्यूल के सेव किए गए artifacts से बनी है; कोई मॉडल दोबारा प्रशिक्षित या rescore नहीं किया गया।"
      : "This report is assembled from each module's saved artifacts; no model was retrained or rescored.",
    "",
  );

  lines.push(
    ...table(
      [hi ? "क्षेत्र" : "Field", hi ? "मान" : "Value"],
      [
        [hi ? "रिपोर्ट तैयार" : "Generated", data.generated_at || "—"],
        [hi ? "मोड" : "Mode", data.mock ? (hi ? "नमूना (mock)" : "Sample (mock)") : hi ? "मापा गया" : "Measured"],
        [
          hi ? "कवरेज" : "Coverage",
          `${data.available_modules ?? 0}/6 ${hi ? "मॉड्यूल" : "modules"}`,
        ],
        ["Schema", data.schema_version ?? 2],
      ],
    ),
    "",
  );

  if (data.mock) {
    lines.push(
      hi
        ? "> **चेतावनी:** ये नमूना संख्याएँ UI प्रदर्शन के लिए हैं, किसी प्रशिक्षित मॉडल का माप नहीं। किसी निष्कर्ष के लिए real mode में artifacts बनाएँ।"
        : "> **Warning:** These are sample numbers for UI demonstration, not measurements of a trained model. Build the real artifacts before drawing conclusions.",
      "",
    );
  }

  lines.push(`## ${hi ? "कार्यकारी सारांश" : "Executive summary"}`, "");
  lines.push(hi ? data.summary_hi : data.summary_en, "");

  lines.push(`### ${hi ? "रिपोर्ट कवरेज" : "Report coverage"}`, "");
  lines.push(
    ...table(
      [hi ? "मॉड्यूल" : "Module", hi ? "स्थिति" : "Status", hi ? "स्रोत" : "Source", hi ? "तैयार" : "Generated"],
      (data.modules ?? []).map((module) => [
        hi ? module.label_hi : module.label_en,
        status[module.status] ?? module.status,
        module.source ?? "—",
        module.generated_at ?? "—",
      ]),
    ),
    "",
  );

  if (data.missing_modules?.length) {
    lines.push(`**${hi ? "अनुपलब्ध" : "Missing"}:** ${data.missing_modules.map(text).join(", ")}`, "");
    const hints = (data.modules ?? []).filter((module) => module.status === "missing" && module.note_en);
    if (hints.length) {
      lines.push(...bulletList(hints.map((module) => `${module.label_en}: ${hi ? module.note_hi || module.note_en : module.note_en}`)), "");
    }
  }

  if (data.datasets?.length) {
    lines.push(`### ${hi ? "मूल्यांकन सेट" : "Evaluation sets"}`, "");
    lines.push(
      ...table(
        [hi ? "सेट" : "Dataset", hi ? "उदाहरण" : "Examples"],
        data.datasets.map((dataset) => [hi ? dataset.label_hi : dataset.label_en, number(dataset.num_examples)]),
      ),
      "",
    );
  }

  if (data.metrics?.length) {
    lines.push(`## ${hi ? "मुख्य मेट्रिक्स" : "Headline metrics"}`, "");
    lines.push(
      ...table(
        [hi ? "कार्य" : "Task", hi ? "मेट्रिक" : "Metric", hi ? "मान" : "Value", hi ? "बेसलाइन" : "Baseline", hi ? "दिशा" : "Direction", hi ? "नोट" : "Note"],
        data.metrics.map((metric) => [
          t[metric.task] ?? metric.task,
          hi ? metric.name_hi : metric.name_en,
          metricValue(metric),
          metric.baseline === null || metric.baseline === undefined ? "—" : metricValue(metric, metric.baseline),
          metric.higher_is_better ? (hi ? "ऊँचा बेहतर" : "Higher is better") : hi ? "कम बेहतर" : "Lower is better",
          hi ? metric.note_hi || "" : metric.note_en || "",
        ]),
      ),
      "",
    );
  }

  if (data.findings?.length) {
    lines.push(`## ${hi ? "मुख्य निष्कर्ष" : "Key findings"}`, "");
    for (const finding of data.findings) {
      lines.push(
        `### ${hi ? finding.title_hi : finding.title_en}`,
        "",
        `_${tone[finding.tone] ?? finding.tone}_`,
        "",
        hi ? finding.body_hi : finding.body_en,
        "",
      );
    }
  }

  lines.push(`## ${hi ? "मॉड्यूल विवरण" : "Module details"}`, "");

  if (data.corpus) {
    const corpus = data.corpus;
    lines.push(`### ${hi ? "कॉर्पस" : "Corpus"}`, "");
    lines.push(
      ...table(
        [hi ? "मेट्रिक" : "Metric", hi ? "मान" : "Value"],
        [
          [hi ? "दस्तावेज़" : "Documents", number(corpus.num_docs)],
          [hi ? "वाक्य" : "Sentences", number(corpus.num_sentences)],
          [hi ? "टोकन" : "Tokens", number(corpus.num_tokens)],
          [hi ? "शब्दावली" : "Vocabulary", number(corpus.vocab_size)],
          [hi ? "एक-बार शब्द" : "Hapax terms", number(corpus.hapax_count)],
          [hi ? "टाइप-टोकन अनुपात" : "Type-token ratio", decimal(corpus.type_token_ratio, 3)],
          [hi ? "औसत वाक्य लंबाई" : "Average sentence length", `${decimal(corpus.avg_sentence_len_tokens, 1)} ${hi ? "टोकन" : "tokens"}`],
          [hi ? "कोड-मिक्स/अंग्रेज़ी" : "Code-mixed / English", percent(corpus.english_or_codemixed_pct)],
          [hi ? "अंकीय टोकन" : "Numeric tokens", percent(corpus.numeric_token_pct)],
        ],
      ),
      "",
    );
    if (corpus.top_terms?.length) {
      lines.push(`**${hi ? "शीर्ष शब्द" : "Top terms"}**`, "");
      lines.push(...table([hi ? "शब्द" : "Term", hi ? "आवृत्ति" : "Count"], corpus.top_terms.map((item) => [item.item, number(item.count)])), "");
    }
    if (Object.keys(corpus.category_counts ?? {}).length) {
      lines.push(
        `**${hi ? "श्रेणी विभाजन" : "Category mix"}**`,
        "",
        ...table(
          [hi ? "श्रेणी" : "Category", hi ? "दस्तावेज़" : "Documents"],
          Object.entries(corpus.category_counts).map(([category, count]) => [category, number(count)]),
        ),
        "",
      );
    }
    if (corpus.warning) lines.push(`> ${text(corpus.warning)}`, "");
  } else {
    lines.push(`### ${hi ? "कॉर्पस" : "Corpus"}`, "", hi ? "_अनुपलब्ध: `python -m scripts.corpus build` चलाएँ।_" : "_Missing: run `python -m scripts.corpus build`._", "");
  }

  if (data.embeddings) {
    const embeddings = data.embeddings;
    lines.push(`### ${hi ? "एम्बेडिंग sanity" : "Embedding sanity"}`, "");
    lines.push(
      ...table(
        [hi ? "मॉडल" : "Model", hi ? "शब्दावली" : "Vocabulary", hi ? "आयाम" : "Dimensions"],
        embeddings.models.map((model) => [model.model, number(model.vocab_size), number(model.dim)]),
      ),
      "",
    );
    if (embeddings.checks?.length) {
      lines.push(
        ...table(
          [hi ? "जाँच" : "Check", hi ? "स्थिति" : "Status", hi ? "विवरण" : "Detail"],
          embeddings.checks.map((check) => [
            hi ? check.label_hi : check.label_en,
            embeddingStatus[check.status] ?? check.status,
            hi ? check.detail_hi : check.detail_en,
          ]),
        ),
        "",
      );
    }
    if (embeddings.probes?.length) {
      lines.push(
        `**${hi ? "neighbour प्रोब" : "Neighbour probes"}**`,
        "",
        ...table(
          [hi ? "शब्द" : "Word", hi ? "मॉडल" : "Model", hi ? "श्रेणी" : "Category", hi ? "हिट दर" : "Hit rate", hi ? "शीर्ष neighbours" : "Top neighbours"],
          embeddings.probes.map((probe) => [
            probe.word,
            probe.model,
            probe.category,
            percent(probe.hit_rate),
            probe.neighbours.map((item) => `${item.word} (${decimal(item.score, 2)})`).join(", "),
          ]),
        ),
        "",
      );
    }
    if (embeddings.warning) lines.push(`> ${text(embeddings.warning)}`, "");
  } else {
    lines.push(`### ${hi ? "एम्बेडिंग" : "Embeddings"}`, "", hi ? "_अनुपलब्ध: `python -m scripts.embeddings` चलाएँ।_" : "_Missing: run `python -m scripts.embeddings`._", "");
  }

  if (data.lm) {
    const lm = data.lm;
    lines.push(`### ${hi ? "भाषा मॉडल" : "Language models"}`, "");
    lines.push(
      ...table(
        [hi ? "मॉडल" : "Model", hi ? "प्रकार" : "Kind", "Train ppl", "Val ppl", "Test ppl", hi ? "आकार" : "Size"],
        lm.models.map((model) => [
          model.model,
          model.kind,
          decimal(model.train_perplexity, 2),
          decimal(model.val_perplexity, 2),
          decimal(model.test_perplexity, 2),
          model.num_params ? `${number(model.num_params)} params` : model.num_ngrams ? `${number(model.num_ngrams)} n-grams` : "—",
        ]),
      ),
      "",
    );
    lines.push(
      hi
        ? `Test वाक्य ${number(lm.test_sentences)}, OOV ${percent(lm.test_oov_rate)}; सर्वोत्तम ${lm.best_model ?? "—"} (${decimal(lm.best_test_perplexity, 1)}). कम perplexity बेहतर है।`
        : `Test sentences ${number(lm.test_sentences)}, OOV ${percent(lm.test_oov_rate)}; best ${lm.best_model ?? "—"} (${decimal(lm.best_test_perplexity, 1)}). Lower perplexity is better.`,
      "",
    );
    if (lm.warning) lines.push(`> ${text(lm.warning)}`, "");
  } else {
    lines.push(`### ${hi ? "भाषा मॉडल" : "Language models"}`, "", hi ? "_अनुपलब्ध: `python -m scripts.lm` चलाएँ।_" : "_Missing: run `python -m scripts.lm`._", "");
  }

  if (data.ner) {
    const ner = data.ner;
    lines.push(`### NER`, "");
    lines.push(
      ...table(
        [hi ? "मॉडल" : "Model", "Precision", "Recall", "F1", "Macro-F1", hi ? "टोकन सटीकता" : "Token accuracy"],
        ner.models.map((model) => [
          model.model,
          decimal(model.micro.precision, 3),
          decimal(model.micro.recall, 3),
          decimal(model.micro.f1, 3),
          decimal(model.macro_f1, 3),
          decimal(model.token_accuracy, 3),
        ]),
      ),
      "",
    );
    lines.push(
      hi
        ? `${number(ner.test_sentences)} test वाक्य, ${number(ner.test_entity_count)} test इकाइयाँ${ner.silver ? "; लेबल silver हैं, इसलिए स्कोर circular है।" : "।"}`
        : `${number(ner.test_sentences)} test sentences, ${number(ner.test_entity_count)} test entities${ner.silver ? "; labels are silver, so the score is circular." : "."}`,
      "",
    );
    if (ner.warning) lines.push(`> ${text(ner.warning)}`, "");
  } else {
    lines.push(`### NER`, "", hi ? "_अनुपलब्ध: `python -m scripts.ner train` चलाएँ।_" : "_Missing: run `python -m scripts.ner train`._", "");
  }

  if (data.intent) {
    const intent = data.intent;
    const best = intent.models.find((model) => model.model === intent.best_model) ?? intent.models[0];
    lines.push(`### ${hi ? "इरादा वर्गीकरण" : "Intent classification"}`, "");
    lines.push(
      ...table(
        [hi ? "मॉडल" : "Model", hi ? "सटीकता" : "Accuracy", "Macro-F1", "CV", hi ? "परीक्षण" : "Test"],
        intent.models.map((model) => [
          model.model,
          percent(model.accuracy),
          decimal(model.macro_f1, 3),
          model.cv_accuracy === null || model.cv_accuracy === undefined ? "—" : `${percent(model.cv_accuracy)} ± ${decimal(model.cv_std, 3)}`,
          `${number(intent.test_examples)} ${hi ? "प्रश्न" : "queries"}`,
        ]),
      ),
      "",
    );
    if (best?.per_class?.length) {
      lines.push(
        `**${hi ? "प्रति वर्ग" : "Per class"} — ${best.model}**`,
        "",
        ...table(
          [hi ? "इरादा" : "Intent", "Precision", "Recall", "F1", "Support"],
          best.per_class.map((row) => [row.label, decimal(row.precision, 3), decimal(row.recall, 3), decimal(row.f1, 3), number(row.support)]),
        ),
        "",
      );
    }
    if (data.confusion?.labels?.length) {
      lines.push(`**${hi ? "Confusion matrix" : "Confusion matrix"}**`, "", ...confusionTable(data.confusion), "");
    }
    if (intent.warning) lines.push(`> ${text(intent.warning)}`, "");
  } else {
    lines.push(`### ${hi ? "इरादा" : "Intent"}`, "", hi ? "_अनुपलब्ध: `python -m scripts.intent` चलाएँ।_" : "_Missing: run `python -m scripts.intent`._", "");
  }

  if (data.retrieval) {
    const retrieval = data.retrieval;
    lines.push(`### ${hi ? "रिट्रीवल" : "Retrieval"}`, "");
    lines.push(
      ...table(
        [hi ? "विधि" : "Method", "Recall@1", "Recall@3", "Recall@5", "MRR", "p50 ms", "p95 ms"],
        retrieval.methods.map((method) => [
          method.label || method.method,
          decimal(method.recall_at_1, 3),
          decimal(method.recall_at_3, 3),
          decimal(method.recall_at_5, 3),
          decimal(method.mrr, 3),
          decimal(method.p50_ms, 1),
          decimal(method.p95_ms, 1),
        ]),
      ),
      "",
    );
    lines.push(
      hi
        ? `${number(retrieval.num_entries)} KB प्रविष्टियाँ, ${number(retrieval.eval_questions)} मूल्यांकन प्रश्न; सर्वोत्तम MRR ${retrieval.best_method ?? "—"} (${decimal(retrieval.best_mrr, 3)}).`
        : `${number(retrieval.num_entries)} KB entries, ${number(retrieval.eval_questions)} evaluation questions; best MRR ${retrieval.best_method ?? "—"} (${decimal(retrieval.best_mrr, 3)}).`,
      "",
    );
    const best = retrieval.methods.find((method) => method.method === retrieval.best_method) ?? retrieval.methods[0];
    if (best?.by_type && Object.keys(best.by_type).length) {
      lines.push(
        `**${hi ? "प्रश्न-प्रकार" : "Question type"} — ${best.label || best.method}**`,
        "",
        ...table(
          [hi ? "प्रकार" : "Type", "n", "Recall@1", "Recall@3", "Recall@5", "MRR"],
          Object.entries(best.by_type).map(([type, row]) => [
            type,
            number(row.n),
            decimal(row.recall_at_1, 3),
            decimal(row.recall_at_3, 3),
            decimal(row.recall_at_5, 3),
            decimal(row.mrr, 3),
          ]),
        ),
        "",
      );
    }
    const errors = Object.entries(retrieval.method_errors ?? {});
    if (errors.length) {
      lines.push(`**${hi ? "विधि त्रुटियाँ" : "Method errors"}**`, "");
      lines.push(...bulletList(errors.map(([method, message]) => `${method}: ${message}`)), "");
    }
    if (retrieval.warning) lines.push(`> ${text(retrieval.warning)}`, "");
  } else {
    lines.push(`### ${hi ? "रिट्रीवल" : "Retrieval"}`, "", hi ? "_अनुपलब्ध: `python -m scripts.retrieval` चलाएँ।_" : "_Missing: run `python -m scripts.retrieval`._", "");
  }

  if (data.error_examples?.length) {
    lines.push(`## ${hi ? "विफलता उदाहरण" : "Failure examples"}`, "");
    lines.push(
      ...table(
        [hi ? "कार्य" : "Task", hi ? "इनपुट" : "Input", hi ? "अपेक्षित" : "Expected", hi ? "अनुमानित" : "Predicted", hi ? "नोट" : "Note"],
        data.error_examples.map((example) => [
          t[example.task] ?? example.task,
          example.input,
          example.expected,
          example.predicted,
          hi ? example.note_hi : example.note_en,
        ]),
      ),
      "",
    );
  }

  if (data.limitations?.length) {
    lines.push(`## ${hi ? "सीमाएँ और नैतिकता" : "Limitations and ethics"}`, "");
    for (const limitation of data.limitations) {
      lines.push(
        `### ${hi ? limitation.title_hi : limitation.title_en}`,
        "",
        `${severity[limitation.severity] ?? limitation.severity} · ${limitationCategory[limitation.category] ?? limitation.category}`,
        "",
        hi ? limitation.body_hi : limitation.body_en,
        "",
      );
    }
  }

  lines.push(
    "---",
    "",
    hi
      ? `Kisan Sahayak · ${data.mock ? "नमूना मूल्यांकन — संख्याएँ माप नहीं हैं।" : "मापा गया मूल्यांकन।"} · ${data.generated_at || ""}`
      : `Kisan Sahayak · ${data.mock ? "Sample evaluation — the numbers are not measurements." : "Measured evaluation."} · ${data.generated_at || ""}`,
    "",
  );

  return lines.join("\n");
}

export function downloadEvaluationMarkdown(data, lang = "en") {
  const markdown = buildEvaluationMarkdown(data, lang);
  const stamp = new Date().toISOString().slice(0, 10);
  const filename = `kisan-sahayak-evaluation-${stamp}.md`;
  const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
