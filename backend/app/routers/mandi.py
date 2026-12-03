from fastapi import APIRouter

import mock.mandi as mock_mandi
from app.deps import dispatch
from app.nlp import mandi
from app.schemas.mandi import MandiOptionsResponse, MandiPriceRequest, MandiPriceResponse

router = APIRouter(prefix="/mandi", tags=["8 · Mandi"])


@router.post("/price", response_model=MandiPriceResponse)
def price(req: MandiPriceRequest):
    return dispatch("mandi", mock_mandi.price, req, real_fn=mandi.price)


@router.get("/options", response_model=MandiOptionsResponse)
def options():
    # Static lists plus one flag; identical in mock and real mode, so it bypasses dispatch.
    return mandi.options()
