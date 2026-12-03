"""Domain lexicons shared by the corpus pipeline and the API."""
from __future__ import annotations

from collections import Counter
from typing import Iterable

from app.nlp.hindi_text import normalize

UNIT_TERMS = frozenset(
    normalize(word)
    for word in """
    मि.ली. लीटर ली. कि.ग्रा. किलोग्राम ग्राम ग्रा. हेक्टेयर हे. एकड़ बीघा क्विंटल क्वि.
    टन से.मी. मि.मी. डिग्री सेल्सियस प्रतिशत ml litre liter l kg g hectare acre quintal
    ton cm mm
    """.split()
)

CHEMICAL_TERMS = frozenset(
    normalize(word).casefold()
    for word in """
    यूरिया डीएपी एनपीके पोटाश सल्फर जिंक बोरॉन कैल्शियम मैग्नीशियम प्रोपिकोनाज़ोल
    मैंकोज़ेब कार्बेंडाजिम इमिडाक्लोप्रिड क्लोरपाइरीफॉस ग्लाइफोसेट फिप्रोनिल
    थायोमेटोक्सम एसीफेट मेटालैक्सिल साइपरमेथ्रिन डाइमेथोएट बेंटोनाइट
    कार्बोफ्यूरान फोरेट ट्राइकोडर्मा नीम गंधक
    urea dap npk potash sulphur sulfur zinc boron calcium magnesium propiconazole
    mancozeb carbendazim imidacloprid chlorpyrifos glyphosate fipronil thiamethoxam
    acetamiprid metalaxyl cypermethrin dimethoate bentonite carbofuran phorate
    trichoderma neem
    """.split()
)

CHEMICAL_SUFFIXES = ("ज़ोल", "सिन", "फॉस", "प्रिड", "कार्ब", "माइसिन", "थ्रिन", "क्लोर")

# Coarse semantic groups used by the embeddings explorer scatter plot.
CROP_TERMS = frozenset(
    normalize(word).casefold()
    for word in """
    गेहूं गेहूँ धान चावल सरसों टमाटर आलू प्याज बैंगन मिर्च चना मक्का जौ बाजरा ज्वार गन्ना कपास
    मूंग उड़द अरहर सोयाबीन मूंगफली तिल राई मटर लहसुन अदरक पालक फूलगोभी पत्तागोभी खीरा कद्दू
    तरबूज खरबूजा आम केला अमरूद संतरा नींबू अंगूर अनार पपीता नारियल
    wheat paddy rice mustard tomato potato onion brinjal eggplant chilli chili gram maize corn
    barley millet sorghum sugarcane cotton soybean groundnut sesame pea garlic ginger spinach
    cauliflower cabbage cucumber pumpkin watermelon muskmelon mango banana guava orange lemon
    grape pomegranate papaya coconut
    """.split()
)

DISEASE_TERMS = frozenset(
    normalize(word).casefold()
    for word in """
    रोग बीमारी रतुआ झुलसा ब्लाइट ब्लास्ट कंडुआ फफूंद फफूंदी माहू इल्ली छेदक सड़न उकठा विषाणु वायरस
    जीवाणु निमेटोड कीट कीटों पीलापन धब्बे मोज़ेक मोजेक रस चूसक तना छेदक पत्ती
    disease rust blight blast mildew fungus fungal aphid borer rot wilt virus bacterial
    nematode pest mosaic
    """.split()
)

PESTICIDE_TERMS = frozenset(
    normalize(word).casefold()
    for word in """
    कीटनाशक फफूंदनाशी खरपतवारनाशी दवा स्प्रे प्रोपिकोनाज़ोल मैंकोज़ेब कार्बेंडाजिम इमिडाक्लोप्रिड
    क्लोरपाइरीफॉस ग्लाइफोसेट फिप्रोनिल थायोमेटोक्सम एसीफेट मेटालैक्सिल साइपरमेथ्रिन डाइमेथोएट
    कार्बोफ्यूरान फोरेट ट्राइकोडर्मा नीम
    pesticide insecticide fungicide herbicide propiconazole mancozeb carbendazim imidacloprid
    chlorpyrifos glyphosate fipronil thiamethoxam acetamiprid metalaxyl cypermethrin dimethoate
    carbofuran phorate trichoderma neem
    """.split()
)


def word_category(word: str) -> str:
    """Return crop | disease | pesticide | other for a normalized word token."""
    key = normalize(word).casefold()
    if key in CROP_TERMS:
        return "crop"
    if key in DISEASE_TERMS:
        return "disease"
    if key in PESTICIDE_TERMS or any(key.endswith(suffix) for suffix in CHEMICAL_SUFFIXES):
        return "pesticide"
    return "other"


def lexicon_counts(freq: Counter, terms: Iterable[str], limit: int = 10) -> list[dict]:
    """Return the most frequent terms from a lexicon present in ``freq``."""
    matched = {term: freq[term] for term in terms if freq.get(term)}
    return [
        {"item": item, "count": count}
        for item, count in sorted(matched.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    ]


def chemical_counts(freq: Counter, limit: int = 10) -> list[dict]:
    """Lexicon matches plus Hindi chemical names that share common suffixes."""
    candidates = set(CHEMICAL_TERMS)
    for token in freq:
        if any(token.endswith(suffix) for suffix in CHEMICAL_SUFFIXES):
            candidates.add(token)
    return lexicon_counts(freq, candidates, limit=limit)
