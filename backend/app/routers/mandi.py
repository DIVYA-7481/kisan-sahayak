from fastapi import APIRouter

import mock.mandi as mock_mandi
from app.deps import dispatch
from app.schemas.mandi import MandiPriceRequest, MandiPriceResponse

router = APIRouter(prefix="/mandi", tags=["8 · Mandi"])


@router.post("/price", response_model=MandiPriceResponse)
def price(req: MandiPriceRequest):
    return dispatch("mandi", mock_mandi.price, req)
