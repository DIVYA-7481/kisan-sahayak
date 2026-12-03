import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from scripts.embeddings.train import TrainingError, train_embeddings  # noqa: E402

client = TestClient(app)
P = "/api/v1"
CATEGORIES = {"crop", "disease", "pesticide", "other"}

DOCS = [
    "गेहूं की फसल में पीला रतुआ रोग होता है। गेहूं के पत्तों पर पीले धब्बे दिखाई देते हैं। गेहूं की बुवाई अक्टूबर में करें।",
    "धान की फसल में झुलसा रोग होता है। धान के खेत में पानी भरा रहता है। धान की रोपाई जून में करें।",
    "सरसों की बुवाई सिंचाई के साथ करें। सरसों में माहू कीट लगता है। सरसों के बीज अच्छे होते हैं।",
    "टमाटर की फसल में झुलसा रोग होता है। टमाटर के पौधों पर धब्बे दिखते हैं। टमाटर की नर्सरी तैयार करें।",
    "यूरिया खाद गेहूं की फसल के लिए डालें। यूरिया की मात्रा अधिक न करें। खाद और पानी संतुलित रखें।",
    "कीटनाशक का छिड़काव सावधानी से करें। कीटनाशक की मात्रा पत्तों पर डालें। कीटनाशक के बाद पानी दें।",
    "गेहूं और धान दोनों अनाज की फसलें हैं। गेहूं और सरसों रबी की फसलें हैं। टमाटर सब्जी की फसल है।",
]


def _write_docs(path: Path) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for index, text in enumerate(DOCS):
            handle.write(json.dumps({"id": f"doc-{index}", "text": text}, ensure_ascii=False) + "\n")


@pytest.fixture
def real_embeddings(tmp_path, monkeypatch):
    pytest.importorskip("gensim")
    pytest.importorskip("sklearn")
    docs_path = tmp_path / "cleaned" / "docs.jsonl"
    docs_path.parent.mkdir(parents=True)
    _write_docs(docs_path)
    model_dir = tmp_path / "models"
    metadata = train_embeddings(
        docs_path,
        model_dir,
        dim=24,
        window=3,
        min_count=1,
        epochs=8,
        workers=1,
    )
    assert metadata["corpus"]["small_corpus"] is True

    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("USE_MOCK_EMBEDDINGS", "false")
    get_settings.cache_clear()
    try:
        yield model_dir
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@pytest.fixture
def missing_embeddings(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "missing-models"))
    monkeypatch.setenv("USE_MOCK_EMBEDDINGS", "false")
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_mock_analogy_returns_ranked_categories():
    response = client.post(
        f"{P}/embeddings/analogy",
        json={
            "positive": ["गेहूं", "धान"],
            "negative": ["सिंचाई"],
            "model": "fasttext",
            "top_k": 5,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is True
    assert body["positive"] == ["गेहूं", "धान"]
    assert body["negative"] == ["सिंचाई"]
    assert len(body["results"]) <= 5
    assert all(item["category"] in CATEGORIES for item in body["results"])


def test_mock_project_and_compare_cover_both_models():
    project = client.post(
        f"{P}/embeddings/project",
        json={"model": "fasttext", "method": "pca", "top_n": 50},
    )
    assert project.status_code == 200, project.text
    points = project.json()["points"]
    assert len(points) >= 3
    assert all(point["category"] in CATEGORIES for point in points)
    assert sum(project.json()["categories"].values()) == len(points)

    compare = client.post(f"{P}/embeddings/compare", json={"word": "टमाटर", "top_k": 5})
    assert compare.status_code == 200, compare.text
    body = compare.json()
    assert body["mock"] is True
    assert [model["model"] for model in body["models"]] == ["fasttext", "word2vec"]
    assert body["models"][0]["neighbors"]
    assert body["models"][1]["neighbors"]
    assert set(body["overlap"]) <= {item["word"] for item in body["models"][0]["neighbors"]}


def test_mock_fasttext_answers_oov_and_word2vec_does_not():
    fasttext = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "गेहूं2", "model": "fasttext", "top_k": 5},
    ).json()
    assert fasttext["in_vocab"] is False
    assert fasttext["subword_fallback"] is True
    assert fasttext["neighbors"]

    word2vec = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "गेहूं2", "model": "word2vec", "top_k": 5},
    ).json()
    assert word2vec["in_vocab"] is False
    assert word2vec["subword_fallback"] is False
    assert word2vec["neighbors"] == []


def test_real_neighbors_include_categories_and_corpus_warning(real_embeddings):
    response = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "गेहूं", "model": "fasttext", "top_k": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    assert body["in_vocab"] is True
    assert body["neighbors"]
    assert all(item["category"] in CATEGORIES for item in body["neighbors"])
    assert body["corpus"]["small_corpus"] is True
    assert body["corpus"]["warning"]


def test_real_fasttext_handles_oov_but_word2vec_does_not(real_embeddings):
    fasttext = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "अज्ञातशब्द", "model": "fasttext", "top_k": 5},
    ).json()
    assert fasttext["in_vocab"] is False
    assert fasttext["subword_fallback"] is True

    word2vec = client.post(
        f"{P}/embeddings/neighbors",
        json={"word": "अज्ञातशब्द", "model": "word2vec", "top_k": 5},
    ).json()
    assert word2vec["in_vocab"] is False
    assert word2vec["neighbors"] == []


def test_real_analogy_returns_a_structured_result(real_embeddings):
    response = client.post(
        f"{P}/embeddings/analogy",
        json={
            "positive": ["गेहूं", "धान"],
            "negative": ["सिंचाई"],
            "model": "fasttext",
            "top_k": 5,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    assert body["model"] == "fasttext"
    assert len(body["results"]) <= 5


def test_real_projection_pca_and_tsne(real_embeddings):
    words = ["गेहूं", "धान", "सरसों", "टमाटर", "यूरिया"]
    for method in ("pca", "tsne"):
        response = client.post(
            f"{P}/embeddings/project",
            json={"model": "fasttext", "method": method, "words": words},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["method"] == method
        assert len(body["points"]) == len(words)
        assert sum(body["categories"].values()) == len(words)
        if method == "pca":
            assert len(body["explained_variance"]) == 2


def test_real_projection_rejects_too_few_words(real_embeddings):
    response = client.post(
        f"{P}/embeddings/project",
        json={"model": "fasttext", "method": "pca", "words": ["गेहूं"]},
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "EMBEDDINGS_PROJECTION_TOO_SMALL"
    assert detail["available"] == 1


def test_real_compare_both_models(real_embeddings):
    response = client.post(f"{P}/embeddings/compare", json={"word": "गेहूं", "top_k": 5})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    assert [model["model"] for model in body["models"]] == ["fasttext", "word2vec"]
    assert body["models"][0]["neighbors"]
    assert body["models"][1]["neighbors"]
    assert 0.0 <= body["overlap_pct"] <= 1.0


def test_missing_models_return_503(missing_embeddings):
    response = client.post(f"{P}/embeddings/neighbors", json={"word": "गेहूं"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "EMBEDDINGS_NOT_BUILT"


def test_training_rejects_a_tiny_corpus(tmp_path):
    docs_path = tmp_path / "docs.jsonl"
    docs_path.write_text(
        json.dumps({"id": "tiny", "text": "गेहूं।"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(TrainingError):
        train_embeddings(docs_path, tmp_path / "models", dim=20, epochs=1)
