import random
from datetime import date, timedelta
from typing import Optional

from app.errors import ResourceNotFound
from app.nlp.hindi_text import normalize
from app.schemas.common import SourceRef
from app.schemas.mandi import MandiPriceRequest, MandiPriceResponse, PricePoint
from mock.data import CROP_ALIASES, MANDI_CROPS

_DEFAULT_MARKET = normalize("आज़ादपुर मंडी")
_DEFAULT_STATE = "दिल्ली"
_ADVISORY = {
    "up": "भाव में तेजी है। भंडारण की सुविधा हो तो बिक्री से पहले दो-तीन दिन भाव पर नज़र रखें।",
    "down": "भाव में गिरावट है। जल्दबाजी में बिक्री से बचें और नजदीकी अन्य मंडियों के भाव भी देखें।",
    "stable": "भाव लगभग स्थिर हैं। बिक्री से पहले अपनी नजदीकी मंडी में भाव की पुष्टि कर लें।",
}


def resolve_crop(name: str) -> Optional[str]:
    key = normalize(name).casefold()
    if key in MANDI_CROPS:
        return key
    return CROP_ALIASES.get(key)


def price(req: MandiPriceRequest) -> MandiPriceResponse:
    crop = resolve_crop(req.crop)
    if crop is None:
        raise ResourceNotFound(
            f"Crop '{req.crop}' is not in the mock price table. Available: {', '.join(MANDI_CROPS)}",
            code="MANDI_CROP_UNKNOWN",
        )
    market = normalize(req.market) if req.market else _DEFAULT_MARKET
    state = normalize(req.state) if req.state else _DEFAULT_STATE

    rng = random.Random(f"{crop}|{market}|{state}")  # deterministic per crop and market
    modal = float(MANDI_CROPS[crop]["base"])
    start = date.today() - timedelta(days=req.days - 1)
    series = []
    for i in range(req.days):
        modal *= 1 + rng.uniform(-0.012, 0.014)
        m = int(round(modal))
        series.append(PricePoint(
            date=start + timedelta(days=i),
            min_price=int(round(m * 0.94)), max_price=int(round(m * 1.07)), modal_price=m,
        ))

    first, last = series[0].modal_price, series[-1].modal_price
    change = round((last - first) / first * 100, 2)
    trend = "up" if change > 1.5 else "down" if change < -1.5 else "stable"
    return MandiPriceResponse(
        crop=MANDI_CROPS[crop]["en"], crop_hi=crop, market=market, state=state,
        district=normalize(req.district) if req.district else None,
        latest=series[-1], series=series, trend=trend, change_pct=change,
        advisory_hi=_ADVISORY[trend],
        source=SourceRef(name="Agmarknet (नमूना डेटा)", url="https://agmarknet.gov.in/"),
        data_mode="mock", markets=[market], mock=True,
    )
