from collections import Counter

from app.nlp.hindi_text import content_tokens, normalize, split_sentences
from app.schemas.summarize import SentenceScore, SummarizeRequest, SummarizeResponse


def summarize(req: SummarizeRequest) -> SummarizeResponse:
    text = normalize(req.text)
    sentences = split_sentences(text)
    if not sentences:
        raise ValueError("Text has no sentences after normalization.")

    toks = [content_tokens(s) for s in sentences]
    freq = Counter(t for ts in toks for t in ts)
    raw = [
        (sum(freq[t] for t in ts) / len(ts) if ts else 0.0) * (1.15 if i == 0 else 1.0)
        for i, ts in enumerate(toks)
    ]
    top = max(raw) or 1.0
    scores = [r / top for r in raw]

    k = min(req.max_sentences, len(sentences))
    chosen = set(sorted(range(len(sentences)), key=lambda i: (-scores[i], i))[:k])
    summary = " ".join(sentences[i] for i in sorted(chosen))
    original_words, summary_words = len(text.split()), len(summary.split())

    return SummarizeResponse(
        summary=summary, method=req.method,
        sentences=[SentenceScore(index=i, text=s, score=round(scores[i], 4), selected=i in chosen)
                   for i, s in enumerate(sentences)],
        num_sentences_in=len(sentences), num_sentences_out=len(chosen),
        original_chars=len(text), summary_chars=len(summary),
        original_words=original_words, summary_words=summary_words,
        compression_ratio=round(summary_words / max(original_words, 1), 3),
        note=("The mock has no sentence-encoder path; showing frequency-scored sentences."
              if req.method == "embedding" else None),
        mock=True,
    )
