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
from app.nlp.hindi_text import split_sentences, tokenize  # noqa: E402
from scripts.corpus import cleaning, encoding  # noqa: E402
from scripts.corpus.ingest import PdfToolMissing, ingest_path  # noqa: E402
from scripts.corpus.stats import build_stats, compute_stats  # noqa: E402

client = TestClient(app)
P = "/api/v1"


def test_encoding_bom_crlf_and_utf8_conversion(tmp_path):
    source = tmp_path / "source.txt"
    source.write_bytes("\ufeffगेहूं\r\nरोग है।\r\n".encode("utf-8"))

    report = encoding.check_file(source)
    assert report["encoding"] == "utf-8-sig"
    assert report["bom"] is True
    assert report["crlf_lines"] == 2
    assert report["valid_utf8"] is True

    decoded = encoding.read_text(source)
    assert decoded.text == "गेहूं\nरोग है।\n"
    assert "\r" not in decoded.text

    target = tmp_path / "out.txt"
    encoding.convert_file(source, target)
    data = target.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in data
    assert data.decode("utf-8") == "गेहूं\nरोग है।\n"


def test_encoding_cp1252_fallback(tmp_path):
    source = tmp_path / "latin.txt"
    source.write_bytes("café\r\n".encode("cp1252"))
    report = encoding.check_file(source)
    assert report["encoding"] == "cp1252"
    assert report["valid_utf8"] is False
    assert encoding.read_text(source).text == "café\n"


def test_html_extraction_drops_navigation_and_english_boilerplate():
    html = """
    <html><head><title>टमाटर सलाह</title><style>.x{}</style></head>
    <body>
      <header><div>किसान सहायता पोर्टल</div></header>
      <nav><a href="/">मुख्य पृष्ठ</a></nav>
      <main>
        <h1>टमाटर में झुलसा</h1>
        <p>मैंकोज़ेब 2.5 ग्राम प्रति लीटर पानी में मिलाएं।</p>
        <p>This advisory is maintained by KVK and ICAR.</p>
        <div>Page 1 of 2</div>
      </main>
      <footer>सभी अधिकार सुरक्षित</footer>
    </body></html>
    """
    text, title = cleaning.extract_html_text(html)
    assert title == "टमाटर सलाह"
    assert "मुख्य पृष्ठ" not in text
    assert "किसान सहायता पोर्टल" not in text

    cleaned = cleaning.clean_text(text)
    assert "मैंकोज़ेब" in cleaned.text
    assert "This advisory" not in cleaned.text
    assert "Page 1 of 2" not in cleaned.text
    assert cleaned.english_fragment_count >= 1
    assert len(cleaned.english_removed_segments) >= 1


def test_english_fragments_are_tagged_before_removal():
    tagged, fragments = cleaning.tag_english_fragments("PM-KISAN की किस्त e-KYC से")
    assert tagged == "<EN>PM-KISAN</EN> की किस्त <EN>e-KYC</EN> से"
    assert [fragment.text for fragment in fragments] == ["PM-KISAN", "e-KYC"]
    assert [fragment.words for fragment in fragments] == [1, 1]


def test_repeated_headers_page_numbers_and_stray_numbers_are_removed():
    texts = [
        "किसान सहायता पोर्टल\nगेहूं में रोग है।\nPage 1 of 2\n12\n",
        "किसान सहायता पोर्टल\nधान में कीट है।\nPage 2 of 2\n",
    ]
    repeated = cleaning.detect_repeated_lines(texts, min_docs=2)
    assert "किसान सहायता पोर्टल" in repeated

    cleaned = cleaning.clean_text(texts[0], repeated_lines=repeated)
    assert "किसान सहायता पोर्टल" not in cleaned.text
    assert "Page 1 of 2" not in cleaned.text
    assert "12" not in cleaned.text
    assert "गेहूं में रोग है" in cleaned.text


def test_stray_number_lines_are_removed_but_measurements_survive():
    cleaned = cleaning.clean_text("2.5 ग्राम दवा।\n12\n1.\n")
    assert "2.5" in cleaned.text
    assert "12" not in cleaned.text
    assert "1." not in cleaned.text


def test_running_header_repeated_across_pages_is_removed():
    text = (
        "किसान सहायता पोर्टल\nगेहूं में रोग है।\n"
        "किसान सहायता पोर्टल\nधान में कीट है।\n"
        "किसान सहायता पोर्टल\nसरसों में खाद दें।\n"
    )
    cleaned = cleaning.clean_text(text)
    assert "किसान सहायता पोर्टल" not in cleaned.text
    assert "गेहूं में रोग है" in cleaned.text
    assert "धान में कीट है" in cleaned.text
    assert "सरसों में खाद दें" in cleaned.text


def test_sentence_segmentation_protects_units_and_decimals():
    text = (
        "रोग दिखते ही 2.5 मि.ली. दवा प्रति हे. डालें। "
        "अगला वाक्य? ठीक है! 3.75 कि.ग्रा. बीज।"
    )
    sentences = split_sentences(text)
    assert len(sentences) == 4
    assert sentences[0].endswith("डालें।")
    assert sentences[1] == "अगला वाक्य?"
    assert sentences[2] == "ठीक है!"
    assert sentences[3] == "3.75 कि.ग्रा. बीज।"


def test_devanagari_tokenization_keeps_matras_and_conjuncts():
    assert tokenize("कृषि विज्ञान केंद्र में छिड़काव") == [
        "कृषि", "विज्ञान", "केंद्र", "में", "छिड़काव",
    ]
    assert tokenize("2.5 मि.ली. प्रति हे. 3.75 कि.ग्रा.") == [
        "2.5", "मि.ली.", "प्रति", "हे.", "3.75", "कि.ग्रा.",
    ]


def test_stats_cover_frequency_distributions_and_lexicons():
    docs = [
        {
            "id": "d1", "source": "KVK", "category": "disease",
            "text": "गेहूं में पीला रतुआ रोग है। प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
        },
        {
            "id": "d2", "source": "ICAR", "category": "price",
            "text": "गेहूं का भाव 2,450 रुपये प्रति क्विंटल है। NPK 19:19:19 डालें।",
        },
    ]
    payload = compute_stats(docs, top_n=10, ngram=2)

    assert payload["num_docs"] == 2
    assert payload["num_sentences"] == 4
    assert payload["num_tokens"] > 0
    assert payload["type_token_ratio"] == round(
        payload["vocab_size"] / payload["num_tokens"], 4
    )
    assert len(payload["coverage_curve"]) == 5
    assert payload["coverage_curve"][0]["target"] == 0.10
    assert payload["coverage_curve"][-1]["types"] <= payload["vocab_size"]
    assert payload["word_frequency"][0]["rank"] == 1
    assert sum(bin_["count"] for bin_ in payload["sentence_length_distribution"]) == payload["num_sentences"]
    assert sum(bin_["count"] for bin_ in payload["word_length_distribution"]) == payload["num_tokens"]
    assert payload["english_or_codemixed_pct"] > 0
    assert payload["numeric_token_pct"] > 0
    assert payload["script_share"]["devanagari"] > 0
    assert payload["category_counts"] == {"disease": 1, "price": 1}
    assert payload["source_counts"] == {"KVK": 1, "ICAR": 1}
    assert any(item["item"] == "मि.ली." for item in payload["top_units"])
    assert any(item["item"] == "प्रोपिकोनाज़ोल" for item in payload["top_chemicals"])
    assert payload["documents"][0]["sentences"]
    assert any(entry["code_mixed_examples"] for entry in payload["documents"])


def test_build_stats_writes_a_consumable_json_artifact(tmp_path):
    docs_path = tmp_path / "docs.jsonl"
    stats_path = tmp_path / "stats.json"
    docs_path.write_text(
        json.dumps({
            "id": "d1", "source": "KVK", "category": "disease",
            "text": "गेहूं में रतुआ रोग है। 2.5 ग्रा. दवा प्रति हे. डालें।",
        }, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    payload = build_stats(docs_path, stats_path, top_n=5, ngram=2)
    loaded = json.loads(stats_path.read_text(encoding="utf-8"))
    assert loaded["num_docs"] == 1
    assert loaded["mock"] is False
    assert loaded["documents"] == payload["documents"]
    assert loaded["coverage_curve"][0]["types"] >= 1


def test_sample_corpus_covers_all_categories_and_sources():
    records = ingest_path(ROOT / "data" / "samples")
    assert len(records) >= 10
    assert {record["category"] for record in records} == {
        "disease", "price", "scheme", "weather", "general",
    }
    assert {"KVK", "ICAR", "Agmarknet"} <= {record["source"] for record in records}


def test_kcc_style_csv_rows_become_documents():
    records = ingest_path(ROOT / "data" / "samples" / "agmarknet" / "gehu_bhav.csv")
    assert len(records) == 3
    assert all(record["category"] == "price" for record in records)
    assert all(record["source"] == "Agmarknet" for record in records)
    assert "2,450" in records[0]["text"]
    assert records[0]["meta"]["crop"] == "गेहूं"


def test_pdf_ingestion_fails_clearly_without_pdftotext(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.corpus.ingest.shutil.which", lambda _name: None)
    pdf = tmp_path / "advisory.pdf"
    pdf.write_bytes(b"%PDF-1.4\n% sample\n")
    with pytest.raises(PdfToolMissing, match="pdftotext"):
        ingest_path(pdf)


@pytest.fixture
def real_corpus(tmp_path, monkeypatch):
    docs = [
        {
            "id": "d1", "source": "KVK", "category": "disease",
            "text": "गेहूं में पीला रतुआ रोग है। प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें।",
        },
        {
            "id": "d2", "source": "ICAR", "category": "price",
            "text": "गेहूं का भाव 2,450 रुपये प्रति क्विंटल है। NPK 19:19:19 डालें।",
        },
    ]
    payload = compute_stats(docs)
    stats_path = tmp_path / "cleaned" / "stats.json"
    stats_path.parent.mkdir(parents=True)
    stats_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("USE_MOCK_CORPUS", "false")
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_real_corpus_endpoint_serves_stats_json(real_corpus):
    response = client.post(f"{P}/corpus/stats", json={"top_n": 5, "ngram": 3})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    assert body["num_docs"] == 2
    assert body["ngram"] == 3
    assert body["top_tokens"]
    assert body["script_share"]["devanagari"] > 0
    assert body["token_script_share"]["devanagari"] > 0
    assert len(body["word_frequency"]) == body["vocab_size"]
    assert body["word_frequency"][0]["rank"] == 1
    assert [point["target"] for point in body["coverage_curve"]] == [0.10, 0.25, 0.50, 0.90, 0.95]
    assert body["coverage_curve"][-1]["types"] <= body["vocab_size"]
    assert body["sentence_length_summary"]["max"] >= 1
    assert body["word_length_summary"]["max"] >= 1
    assert sum(bin_["count"] for bin_ in body["sentence_length_distribution"]) == body["num_sentences"]
    assert sum(bin_["count"] for bin_ in body["word_length_distribution"]) == body["num_tokens"]
    assert any(item["item"] == "मि.ली." for item in body["top_units"])
    assert any(item["item"] == "प्रोपिकोनाज़ोल" for item in body["top_chemicals"])
    assert body["english_or_codemixed_pct"] > 0
    assert body["numeric_token_pct"] > 0


def test_real_corpus_endpoint_applies_category_and_source_filters(real_corpus):
    response = client.post(
        f"{P}/corpus/stats",
        json={"category": "disease", "source": "KVK", "top_n": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["num_docs"] == 1
    assert body["category_counts"] == {"disease": 1}
    assert body["source_counts"] == {"KVK": 1}

    empty = client.post(f"{P}/corpus/stats", json={"source": "missing"})
    assert empty.status_code == 200
    assert empty.json()["num_docs"] == 0
    assert empty.json()["top_tokens"] == []


def test_upload_analysis_runs_the_real_pipeline_in_mock_mode():
    response = client.post(
        f"{P}/corpus/analyze",
        json={
            "filename": "advisory.txt",
            "text": (
                "गेहूं में पीला रतुआ रोग है। "
                "प्रोपिकोनाज़ोल 1 मि.ली. प्रति लीटर पानी में छिड़कें। "
                "NPK 19:19:19 का 5 ग्राम प्रति लीटर घोल बनाएं।"
            ),
            "top_n": 10,
            "ngram": 2,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mock"] is False
    assert body["num_docs"] == 1
    assert body["source_counts"] == {"Uploaded": 1}
    assert body["num_tokens"] > 0
    assert body["top_tokens"]
    assert body["word_frequency"]
    assert body["coverage_curve"][0]["target"] == 0.10
    assert body["sentence_length_summary"]["max"] >= 1
    assert any(item["item"] == "मि.ली." for item in body["top_units"])
    assert any(item["item"] == "प्रोपिकोनाज़ोल" for item in body["top_chemicals"])
    assert body["english_or_codemixed_pct"] > 0
    assert body["generated_at"]


def test_upload_analysis_rejects_empty_files_and_unknown_types():
    empty = client.post(f"{P}/corpus/analyze", json={"filename": "empty.txt", "text": "   "})
    assert empty.status_code == 422
    assert empty.json()["detail"]["code"] == "CORPUS_TEXT_EMPTY"

    wrong_type = client.post(
        f"{P}/corpus/analyze",
        json={"filename": "data.csv", "text": "गेहूं का भाव 2450 रुपये"},
    )
    assert wrong_type.status_code == 422
    assert wrong_type.json()["detail"]["code"] == "CORPUS_FILE_TYPE"


def test_real_corpus_without_stats_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("USE_MOCK_CORPUS", "false")
    get_settings.cache_clear()
    try:
        response = client.post(f"{P}/corpus/stats", json={})
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "CORPUS_NOT_BUILT"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
