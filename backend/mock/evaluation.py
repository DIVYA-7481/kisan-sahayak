"""Mock evaluation report for the dashboard's final page.

The numbers are illustrative sample values, not measurements of a trained system.
"""
from datetime import date

from app.schemas.evaluation import (
    ConfusionMatrix,
    ErrorExample,
    EvalDataset,
    EvalMetric,
    EvaluationRequest,
    EvaluationResponse,
)

_DATASETS = [
    EvalDataset(key="corpus", label_hi="कॉर्पस दस्तावेज़", label_en="Corpus documents", num_examples=1248),
    EvalDataset(key="ner", label_hi="NER वाक्य", label_en="NER sentences", num_examples=1860),
    EvalDataset(key="intent", label_hi="इरादा उदाहरण", label_en="Intent examples", num_examples=2500),
    EvalDataset(key="retrieval", label_hi="रिट्रीवल क्वेरी", label_en="Retrieval queries", num_examples=320),
]

_METRICS = [
    EvalMetric(
        task="intent", name_hi="सटीकता", name_en="Accuracy", value=0.914, baseline=0.842,
        note_hi="TF-IDF + Logistic Regression बनाम कीवर्ड बेसलाइन।",
        note_en="TF-IDF + Logistic Regression vs keyword baseline.",
    ),
    EvalMetric(
        task="intent", name_hi="मैक्रो F1", name_en="Macro F1", value=0.891, baseline=0.811,
        note_hi="पाँचों इरादा वर्गों का अनियमित औसत।",
        note_en="Unweighted average across the five intent classes.",
    ),
    EvalMetric(
        task="ner", name_hi="इकाई-स्तरीय F1", name_en="Entity-level F1", value=0.863, baseline=0.742,
        note_hi="CRF बनाम gazetteer बेसलाइन; सीमा और लेबल दोनों सही होने पर गिना गया।",
        note_en="CRF vs gazetteer baseline; a match needs both boundary and label.",
    ),
    EvalMetric(
        task="retrieval", name_hi="MRR@5", name_en="MRR@5", value=0.781, baseline=0.612,
        note_hi="पहले सही दस्तावेज़ के रैंक का व्युत्क्रम।",
        note_en="Reciprocal rank of the first relevant document.",
    ),
    EvalMetric(
        task="retrieval", name_hi="nDCG@5", name_en="nDCG@5", value=0.806, baseline=0.638,
        note_hi="शीर्ष 5 परिणामों की रैंक-संवेदी गुणवत्ता।",
        note_en="Rank-aware quality of the top five results.",
    ),
    EvalMetric(
        task="lm", name_hi="ट्राइग्राम perplexity", name_en="Trigram perplexity", value=181.4,
        baseline=244.8, unit="ppl", higher_is_better=False,
        note_hi="कम मान बेहतर है; MuRIL की pseudo-perplexity इससे सीधे तुलनीय नहीं है।",
        note_en="Lower is better; MuRIL pseudo-perplexity is not directly comparable.",
    ),
]

_CONFUSION = ConfusionMatrix(
    labels=["disease", "price", "scheme", "weather", "general"],
    matrix=[
        [188, 2, 3, 4, 3],
        [1, 176, 5, 2, 4],
        [2, 4, 171, 1, 6],
        [5, 1, 2, 182, 4],
        [4, 3, 5, 3, 178],
    ],
)

_ERRORS = [
    ErrorExample(
        task="intent",
        input="गेहूं का भाव बताइए और बीमा की जानकारी भी दीजिए",
        expected="price",
        predicted="scheme",
        note_hi="एक ही प्रश्न में दो इरादे हैं; अभी क्लासिफायर एक लेबल चुनता है।",
        note_en="The query contains two intents; the classifier currently returns one label.",
    ),
    ErrorExample(
        task="ner",
        input="पत्तियों पर पीले धब्बे और माहू दिख रहे हैं",
        expected="DISEASE: माहू",
        predicted="O",
        note_hi="कीट शब्द संदर्भ-सूची में नहीं था; PEST लेबल का निर्णय लंबित है।",
        note_en="The pest term was not in the gazetteer; the PEST label decision is pending.",
    ),
    ErrorExample(
        task="retrieval",
        input="खरीफ में सिंचाई कब करें",
        expected="D007",
        predicted="D010",
        note_hi="मौसम और सिंचाई दोनों से जुड़े शब्दों ने गलत दस्तावेज़ को ऊपर रखा।",
        note_en="Weather and irrigation cues promoted the wrong document.",
    ),
    ErrorExample(
        task="summarize",
        input="कीटनाशक की मात्रा और सुरक्षा पर एक लंबा अनुच्छेद",
        expected="सुरक्षा सावधानी वाला वाक्य",
        predicted="कीटनाशक का नाम वाला वाक्य",
        note_hi="वाक्य स्कोरर दुर्लभ सुरक्षा शब्द को कम महत्व देता है।",
        note_en="The sentence scorer underweights the rare safety term.",
    ),
]


def summary(req: EvaluationRequest) -> EvaluationResponse:
    return EvaluationResponse(
        generated_at=f"{date.today().isoformat()}T09:30:00+00:00",
        datasets=_DATASETS,
        metrics=_METRICS,
        confusion=_CONFUSION,
        error_examples=_ERRORS if req.include_examples else [],
        summary_hi=(
            "नमूना रिपोर्ट: सभी मॉडल अपने-अपने बेसलाइन से बेहतर हैं। सबसे बड़ा सुधार रिट्रीवल में है, "
            "जबकि NER में कीट नामों और सीमा-निर्धारण पर अभी काम बाकी है। ये संख्याएँ केवल UI के लिए "
            "नमूना हैं, किसी प्रशिक्षित मॉडल का मापन नहीं।"
        ),
        summary_en=(
            "Sample report: every model is ahead of its baseline. Retrieval shows the largest gain, "
            "while NER still needs work on pest names and boundary detection. These figures are UI "
            "samples, not measurements of a trained model."
        ),
        mock=True,
    )
