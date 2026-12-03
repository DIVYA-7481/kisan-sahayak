"""Source/category normalization and deterministic document ids."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Optional

CATEGORIES = ("disease", "price", "scheme", "weather", "general")

_SOURCE_ALIASES = {
    "kvk": "KVK",
    "krishi vigyan kendra": "KVK",
    "केवीके": "KVK",
    "कृषि विज्ञान केंद्र": "KVK",
    "icar": "ICAR",
    "भारतीय कृषि अनुसंधान परिषद": "ICAR",
    "pib": "कृषि मंत्रालय/PIB",
    "कृषि मंत्रालय": "कृषि मंत्रालय/PIB",
    "ministry of agriculture": "कृषि मंत्रालय/PIB",
    "agriwelfare": "कृषि मंत्रालय/PIB",
    "pmkisan": "कृषि मंत्रालय/PIB",
    "pm-kisan": "कृषि मंत्रालय/PIB",
    "agmarknet": "Agmarknet",
    "mandi": "Agmarknet",
    "मंडी": "Agmarknet",
    "wikipedia": "Wikipedia",
    "hi.wikipedia": "Wikipedia",
    "विकिपीडिया": "Wikipedia",
    "kcc": "KCC",
    "kisan call centre": "KCC",
    "kisan call center": "KCC",
    "किसान कॉल सेंटर": "KCC",
    "news": "Agri News",
    "agri news": "Agri News",
    "kisan tak": "Agri News",
    "krishi jagran": "Agri News",
}

_CATEGORY_ALIASES = {
    "disease": "disease",
    "diseases": "disease",
    "pest": "disease",
    "pests": "disease",
    "plant protection": "disease",
    "crop protection": "disease",
    "रोग": "disease",
    "कीट": "disease",
    "बीमारी": "disease",
    "कीट-रोग": "disease",
    "फसल सुरक्षा": "disease",
    "price": "price",
    "prices": "price",
    "mandi": "price",
    "market": "price",
    "भाव": "price",
    "मंडी": "price",
    "कीमत": "price",
    "दाम": "price",
    "agmarknet": "price",
    "scheme": "scheme",
    "schemes": "scheme",
    "subsidy": "scheme",
    "insurance": "scheme",
    "योजना": "scheme",
    "सब्सिडी": "scheme",
    "बीमा": "scheme",
    "pm-kisan": "scheme",
    "pmkisan": "scheme",
    "kcc": "scheme",
    "weather": "weather",
    "forecast": "weather",
    "मौसम": "weather",
    "पूर्वानुमान": "weather",
    "बारिश": "weather",
    "general": "general",
    "advisory": "general",
    "cultivation": "general",
    "fertilizer": "general",
    "खाद": "general",
    "सामान्य": "general",
    "सलाह": "general",
    "package of practices": "general",
    "crop production": "general",
}

# Weighted Hindi/English cues. A category needs a positive score; ties keep the
# first entry in CATEGORY_ORDER.
_CATEGORY_CUES = {
    "disease": {
        "रोग": 4, "कीट": 3, "रतुआ": 4, "झुलसा": 4, "धब्बे": 2, "इल्ली": 3, "माहू": 3,
        "उपचार": 2, "छिड़काव": 2, "दवा": 2, "लक्षण": 3, "फफूंद": 3, "विषाणु": 2,
        "प्रकोप": 3, "कीटनाशक": 3, "रोगग्रस्त": 4,
    },
    "price": {
        "मंडी": 3, "भाव": 3, "कीमत": 3, "दाम": 2, "बाजार": 1, "नीलामी": 2, "एमएसपी": 3,
        "समर्थन मूल्य": 3, "क्विंटल": 1, "रुपये": 1, "price": 2, "mandi": 2,
    },
    "scheme": {
        "योजना": 3, "सब्सिडी": 3, "पीएम-किसान": 4, "पीएम किसान": 4, "सम्मान निधि": 3,
        "किस्त": 2, "बीमा": 2, "आवेदन": 1, "पात्रता": 2, "लाभ": 1, "क्रेडिट कार्ड": 2,
        "ई-केवाईसी": 1, "e-kyc": 1, "scheme": 2, "subsidy": 2,
    },
    "weather": {
        "मौसम": 4, "बारिश": 3, "वर्षा": 3, "तापमान": 3, "पूर्वानुमान": 4, "ओले": 2,
        "सूखा": 2, "बाढ़": 2, "आर्द्रता": 2, "हवा": 1, "डिग्री": 1, "weather": 2,
    },
    "general": {
        "खाद": 2, "उर्वरक": 2, "बुवाई": 2, "सिंचाई": 2, "फसल": 1, "उत्पादन": 2,
        "मिट्टी": 2, "बीज": 1, "किस्म": 2, "कटाई": 2, "fertilizer": 2,
    },
}
_CATEGORY_ORDER = ("disease", "price", "scheme", "weather", "general")


def canonical_source(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    if not cleaned:
        return None
    key = cleaned.casefold()
    return _SOURCE_ALIASES.get(key, cleaned)


def canonical_category(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    key = re.sub(r"\s+", " ", str(value)).strip().casefold()
    return _CATEGORY_ALIASES.get(key)


def infer_category(text: str, default: str = "general") -> str:
    lowered = (text or "").casefold()
    scores = {}
    for category, cues in _CATEGORY_CUES.items():
        score = sum(weight for cue, weight in cues.items() if cue.casefold() in lowered)
        if score:
            scores[category] = score
    if not scores:
        return default
    best = max(scores.values())
    for category in _CATEGORY_ORDER:
        if scores.get(category) == best:
            return category
    return default


def infer_source_from_path(path: Path, root: Path) -> str:
    path, root = Path(path), Path(root)
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        parts = path.parts
    if len(parts) > 1:
        candidate = parts[0]
    else:
        candidate = path.parent.name
    return canonical_source(candidate) or "Unknown"


def read_sidecar_meta(path: Path) -> dict:
    """Read ``file.ext.meta.json`` or a directory-level ``metadata.json`` entry."""
    path = Path(path)
    candidates = [path.with_name(path.name + ".meta.json")]
    for candidate in candidates:
        if candidate.is_file():
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                return {}
            return payload if isinstance(payload, dict) else {}
    directory_meta = path.parent / "metadata.json"
    if directory_meta.is_file():
        try:
            payload = json.loads(directory_meta.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return {}
        if isinstance(payload, dict):
            entry = payload.get(path.name)
            if isinstance(entry, dict):
                return entry
    return {}


def stable_id(relative_path: str, index: Optional[int] = None) -> str:
    """Deterministic, ASCII-safe id; the hash keeps same-named files distinct."""
    stem = Path(relative_path).stem
    slug = re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").lower() or "doc"
    digest = hashlib.sha1(str(relative_path).encode("utf-8")).hexdigest()[:8]
    base = f"{slug}-{digest}"
    return f"{base}-{index:04d}" if index is not None else base
