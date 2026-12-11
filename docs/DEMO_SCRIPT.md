# Kisan Sahayak: 2-minute demo script

For the presenter at the judging table. One driver clicks; one speaker talks (one person can do both). Narration is
in English with the Hindi query shown on screen; switch narration to Hindi if the judges prefer.

The numbers in brackets are what the **lite** setup (`make train-lite`, TF-IDF + CRF) produced on the tracked data.
With the full transformer stack they differ slightly, so read them off the screen rather than from this page.

---

## Before you go on (T-15 minutes)

- [ ] Stack running in **real mode** with warm-up: `docker compose up -d` (compose sets `USE_MOCK=false`,
      `WARM_MODELS=true`) or locally `USE_MOCK=false WARM_MODELS=true` + `make dev`.
- [ ] Morning of the demo: `python -m scripts.mandi` refreshes real Agmarknet prices (needs `DATA_GOV_API_KEY`; ~5 min).
- [ ] `python scripts/demo_check.py --base http://localhost:8080/api/v1` prints **READY** (local dev: no `--base`).
      This also makes the models warm.
- [ ] Browser at 110-125 % zoom, light theme, Hindi UI, sidebar expanded. Close other tabs and notifications.
- [ ] Open three tabs in this order: `/chat`, `/services?tab=mandi`, `/evaluation`. Leave `/chat` active and click
      **नई बातचीत / New chat** so the conversation is empty.
- [ ] Mic and read-aloud stay **off** (Chrome speech goes to Google's servers and needs good Wi-Fi). Use voice only if
      the room's network is good and you have rehearsed it.
- [ ] Backup: a second terminal ready with `USE_MOCK=true` (section "If something breaks").

---

## The script (2:00)

| Time | Do | Say |
| --- | --- | --- |
| **0:00-0:15** | Chat page visible, empty conversation. | "Millions of Indian farmers ask the same questions every season: what is this disease, what is today's price, which scheme applies to me. Most of them ask in Hindi, often mixed with English. Kisan Sahayak answers in Hindi and shows exactly where every answer came from." |
| **0:15-0:40** | Tap the **डेमो सवाल / Demo question** chip (or type it): **टमाटर की पत्तियों पर काले धब्बे आ गए हैं, क्या करूँ?** Wait for the answer (under a second when warm). | "A farmer writes: *black spots have appeared on my tomato leaves, what should I do?* The answer is a short Hindi advisory from a KVK document: the symptoms, then the treatment, mancozeb at 2.5 grams per litre." Point at the chips: "It recognised the crop **टमाटर**, the plant part **पत्तियों** and the symptom **काले धब्बे**. The source badge says **KVK**, and every answer ends with this safety note: *confirm any pesticide dose with your KVK and read the label.*" |
| **0:40-1:10** | Click **मुझे यह उत्तर कैसे मिला / How I got this answer**. Point to each part as you name it. | "Nothing is hidden. Step one, intent: **disease** [0.86]. Step two, entities from our CRF tagger. Step three, retrieval from a 142-entry knowledge base; you can see the matched words highlighted in the passage. Step four, TextRank picks the most relevant lines. Each stage shows its latency." Point at the threshold marker: "If confidence falls below 0.5, the bot does not guess. It says *I'm not sure, please contact your nearest KVK.* For farm advice, a wrong answer is worse than no answer." |
| **1:10-1:30** | Tap the follow-up chip **टमाटर का मंडी भाव देखें**. The Services page opens with टमाटर pre-filled. | "The follow-ups are actions. This one opens today's tomato mandi prices: minimum, maximum, modal price and the trend. The banner says **sample data**, because without a data.gov.in key we never present illustrative numbers as real prices." |
| **1:30-1:50** | Switch to the `/evaluation` tab. Scroll from the headline tiles to the **limitations** cards. | "Every model is measured, not just demoed. Intent accuracy [0.75], retrieval MRR [0.69], NER, language-model perplexity and embeddings, all generated from the trained artifacts. And we list our limitations: the data is small and partly hand-written, and wrong advice is the top risk. That's why the fallback and safety note exist." |
| **1:50-2:00** | Back to the chat tab. | "Kisan Sahayak: Hindi-first, transparent, and honest about uncertainty. Happy to take questions or show any of the nine pages." |

About 280 spoken words, which fits in two minutes at a calm pace. If you are running long, drop the evaluation step
(1:30-1:50) and close straight after the mandi tab.

---

## If something breaks

| Problem | Recovery (do not debug live) |
| --- | --- |
| Answer is the KVK fallback | Models missing. Say "this is the low-confidence path, which is a feature", then switch to the mock backup. |
| Spinner over ~5 s | The first call is loading models. Keep talking through the 0:15 line; it appears. Next time run `demo_check.py` first. |
| API down / network error banner | Restart with mock data: `USE_MOCK=true docker compose up -d` (or `USE_MOCK=true` + uvicorn). Mock answers are labelled "(नमूना)"; say so. |
| Projector garbles Devanagari | Switch the UI to English with the top-bar toggle; the query and answer stay Hindi but the chrome is readable. |

---

## Likely questions

**Why is there a fertiliser (NPK) line in a disease answer?**
The reply is extracted word for word from the KVK advisory, which also recommends a foliar nutrient spray. We select
sentences; we never generate dosages, so the bot cannot invent a number. Next step: split advisories into
topic-level passages so treatment and nutrition lines are separated.

**Is it early blight or late blight?**
Black leaf spots fit both. The top passage is the early-blight (अगेती झुलसा) advisory, and the first follow-up chip
offers the late-blight (पछेती झुलसा) answer. Telling them apart needs a field visit or a photo, which is why the
safety note sends farmers to their KVK.

**How accurate is it?**
Intent: 0.75 (TF-IDF) and 0.925 (MuRIL) on a 40-query test set. Retrieval: Recall@1 0.62 (TF-IDF) and 0.77 (dense).
The seed data was written by the team, so real farmer queries will score lower. The evaluation page says this
itself.

**What about Hinglish ("tamatar ke patton par kale dhabbe")?**
The intent model handles it. TF-IDF retrieval cannot match Latin-script words against a Devanagari knowledge base,
so the evidence score stays low and the bot falls back to the KVK message instead of answering wrongly (we have a
test for this). Dense retrieval does better. Transliterating Hinglish to Devanagari before retrieval is the next fix.

**Do you store farmers' data?**
No. Chat history lives in the browser and nothing is persisted on the server. Voice input in Chrome sends audio to
Google; a self-hosted Whisper or AI4Bharat route is the planned replacement.

**Why not an LLM?**
Extractive answers are traceable to a named source and cannot hallucinate a dose. An LLM-based rewriter is possible
but would need a faithfulness check; it is on the roadmap, not in the demo.
