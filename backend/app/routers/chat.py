from fastapi import APIRouter

import mock.chat as mock_chat
from app.deps import dispatch
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["7 · Chatbot"])


@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest):
    return dispatch("chat", mock_chat.reply, req)
