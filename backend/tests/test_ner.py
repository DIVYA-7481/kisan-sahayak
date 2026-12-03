import json
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.nlp.gazetteer import dosage_spans, gazetteer_spans  # noqa: E402
from app.nlp.hindi_text import tokenize  # noqa: E402
from app.nlp.ner_data import bio_entities, repair_bio, spans_to_bio  # noqa: E402
from app.nlp.ner_eval import evaluate  # noqa: E402
from scripts.ner.train import train_ner  # noqa: E402

client = TestClient(app)
P = "/api/v1"
GAZETTEER = ROOT / "data" / "gazetteer" / "agri_gazetteer.tsv"
DOCS = [
    "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है। प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
    "टमाटर में पछेती झुलसा रोग से पत्तियाँ सूख रही हैं। मैंकोज़ेब 2.5 ग्राम प्रति लीटर का छिड़काव करें।",
    "धान की फसल में तना छेदक लगा है। करनाल में किसान यूरिया कम डालें।",
    "सरसों में माहू कीट फूलों का रस चूसता है। नीम तेल 5 मि.ली. प्रति लीटर पानी में घोलें।",
    "आलू की जड़ों में सड़न दिख रही है। बिहार के किसान डीएपी संतुलित मात्रा में डालें।",
    "मक्का में फॉल आर्मीवर्म का प्रकोप है। इमिडाक्लोप्रिड का छिड़काव विशेषज्ञ की सलाह से करें।",
]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    docs = tmp_path / "data" / "cleaned" / "docs.jsonl"
    docs.parent.mkdir(parents=True)
    with docs.open("w", encoding="utf-8") as handle:
        for i, text in enumerate(DOCS):
            handle.write(json.dumps({"id": f"d{i}", "text": text, "source": "KVK"}, ensure_ascii=False) + "\n")
    (tmp_path / "data" / "gazetteer").mkdir()
    shutil.copy(GAZETTEER, tmp_path / "data" / "gazetteer" / GAZETTEER.name)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    get_settings.cache_clear()
    try:
        yield tmp_path / "data"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_spans_to_bio_and_back():
    text = "पंजाब में पीला रतुआ है"
    tokens, tags = spans_to_bio(text, [{"start": 0, "end": 5, "label": "LOCATION"},
                                       {"start": 10, "end": 19, "label": "DISEASE"}])
    assert tokens == ["पंजाब", "में", "पीला", "रतुआ", "है"]
    assert tags == ["B-LOCATION", "O", "B-DISEASE", "I-DISEASE", "O"]
    assert bio_entities(tags) == [(0, 1, "LOCATION"), (2, 4, "DISEASE")]


@pytest.mark.parametrize("span", [
    {"start": 1, "end": 5, "label": "LOCATION"},   # starts inside a token
    {"start": 0, "end": 5, "label": "PEST"},       # unknown label
])
def test_spans_to_bio_rejects_bad_spans(span):
    with pytest.raises(ValueError):
        spans_to_bio("पंजाब में पीला रतुआ है", [span])


def test_overlapping_spans_are_rejected():
    with pytest.raises(ValueError):
        spans_to_bio("पीला रतुआ है", [{"start": 0, "end": 9, "label": "DISEASE"},
                                      {"start": 5, "end": 9, "label": "DISEASE"}])


def test_repair_bio_turns_stray_inside_tags_into_begins():
    assert repair_bio(["O", "I-CROP", "I-CROP", "I-DISEASE"]) == ["O", "B-CROP", "I-CROP", "B-DISEASE"]


def test_gazetteer_longest_match_and_dosage_rule():
    tokens = tokenize("गेहूं में पीला रतुआ है, प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर डालें")
    labels = {(" ".join(tokens[s:e]), label) for s, e, label in gazetteer_spans(tokens)}
    assert ("पीला रतुआ", "DISEASE") in labels and ("गेहूं", "CROP") in labels
    dosage = [" ".join(tokens[s:e]) for s, e, _ in dosage_spans(tokens)]
    assert dosage == ["1 मि.ली. प्रति लीटर"]


def test_evaluate_counts_exact_entity_matches():
    gold = [["B-CROP", "O", "B-DISEASE", "I-DISEASE"]]
    pred = [["B-CROP", "O", "B-DISEASE", "O"]]  # disease boundary is wrong
    result = evaluate(gold, pred)
    crop = next(row for row in result["per_label"] if row["label"] == "CROP")
    disease = next(row for row in result["per_label"] if row["label"] == "DISEASE")
    assert crop["f1"] == 1.0 and disease["f1"] == 0.0
    assert result["micro"]["precision"] == 0.5 and result["micro"]["recall"] == 0.5
    labels = result["confusion"]["labels"]
    assert result["confusion"]["matrix"][labels.index("DISEASE")][labels.index("O")] == 1


def test_sentences_include_tokens_and_gazetteer_suggestions(data_dir):
    r = client.post(f"{P}/ner/sentences", json={"limit": 3})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 12 and body["annotated"] == 0 and len(body["sentences"]) == 3
    first = body["sentences"][0]
    assert first["tokens"][0]["text"] == "पंजाब"
    suggested = {(first["text"][s["start"]:s["end"]], s["label"]) for s in first["suggestions"]}
    assert ("पीला रतुआ", "DISEASE") in suggested


def test_save_writes_bio_and_conll_and_merges(data_dir):
    sentence = client.post(f"{P}/ner/sentences", json={"limit": 1}).json()["sentences"][0]
    payload = {"annotations": [{"id": sentence["id"], "text": sentence["text"], "doc_id": sentence["doc_id"],
                                "spans": sentence["suggestions"]}]}
    r = client.post(f"{P}/ner/annotations/save", json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 1 and r.json()["label_counts"]["DISEASE"] == 1

    annotated = data_dir / "annotated"
    bio = json.loads((annotated / "ner_bio.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert bio["tokens"][0] == "पंजाब" and "B-DISEASE" in bio["tags"]
    conll = (annotated / "ner.conll").read_text(encoding="utf-8")
    assert conll.startswith(f"# id = {sentence['id']}\n") and "रतुआ\tI-DISEASE" in conll

    second = client.post(f"{P}/ner/sentences", json={"offset": 1, "limit": 1}).json()["sentences"][0]
    client.post(f"{P}/ner/annotations/save", json={"annotations": [{"id": second["id"], "text": second["text"]}]})
    loaded = client.post(f"{P}/ner/annotations", json={}).json()
    assert loaded["total"] == 2
    assert client.post(f"{P}/ner/sentences", json={"only_unannotated": True}).json()["total"] == 10


def test_save_rejects_misaligned_spans(data_dir):
    sentence = client.post(f"{P}/ner/sentences", json={"limit": 1}).json()["sentences"][0]
    r = client.post(f"{P}/ner/annotations/save", json={"annotations": [
        {"id": sentence["id"], "text": sentence["text"], "spans": [{"start": 1, "end": 4, "label": "CROP"}]}
    ]})
    assert r.status_code == 422
    assert r.json()["detail"]["code"] == "ANNOTATION_INVALID"


def test_sentences_without_corpus_return_503(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "empty"))
    get_settings.cache_clear()
    try:
        r = client.post(f"{P}/ner/sentences", json={})
        assert r.status_code == 503 and r.json()["detail"]["code"] == "CORPUS_NOT_BUILT"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@pytest.fixture
def trained_crf(data_dir, monkeypatch):
    pytest.importorskip("sklearn_crfsuite")
    sentences = client.post(f"{P}/ner/sentences", json={"limit": 100}).json()["sentences"]
    client.post(f"{P}/ner/annotations/save", json={"annotations": [
        {"id": s["id"], "text": s["text"], "spans": s["suggestions"]} for s in sentences
    ]})
    metrics = train_ner(data_dir / "annotated" / "ner_annotations.jsonl", data_dir.parent / "models" / "ner",
                        transformer=False, max_iterations=50)
    monkeypatch.setenv("USE_MOCK_NER", "false")
    get_settings.cache_clear()
    return metrics


def test_crf_training_writes_metrics(trained_crf):
    assert trained_crf["dataset"]["num_sentences"] == 12
    assert set(trained_crf["models"]) == {"crf"}
    assert trained_crf["transformer_error"]
    assert trained_crf["warning"]


def test_real_predict_compare_and_metrics(trained_crf):
    text = "पंजाब में गेहूं की पत्तियों पर पीला रतुआ दिख रहा है"
    r = client.post(f"{P}/ner/predict", json={"text": text, "model": "crf"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mock"] is False and len(body["tags"]) == len(body["tokens"])
    for entity in body["entities"]:
        assert body["text"][entity["start"]:entity["end"]] == entity["text"]
        assert 0 <= entity["score"] <= 1

    compare = client.post(f"{P}/ner/compare", json={"text": text}).json()
    crf, transformer = compare["outputs"]
    assert crf["available"] is True and transformer["available"] is False and transformer["error"]
    assert compare["agreement"] is None

    metrics = client.post(f"{P}/ner/metrics", json={}).json()
    assert [m["model"] for m in metrics["models"]] == ["crf"]
    assert len(metrics["models"][0]["confusion"]["labels"]) == 9

    assert client.post(f"{P}/ner/predict", json={"text": text, "model": "transformer"}).status_code == 503


def test_mock_compare_and_metrics_shapes():
    compare = client.post(f"{P}/ner/compare", json={"text": "पंजाब में गेहूं की पत्तियों पर पीला रतुआ है"}).json()
    assert compare["mock"] is True and [o["model"] for o in compare["outputs"]] == ["crf", "transformer"]
    assert 0 <= compare["agreement"] <= 1
    metrics = client.post(f"{P}/ner/metrics", json={}).json()
    assert metrics["mock"] is True and len(metrics["models"]) == 2
    matrix = metrics["models"][0]["confusion"]["matrix"]
    assert len(matrix) == 9 and all(len(row) == 9 for row in matrix)
