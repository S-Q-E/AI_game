from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from ..db import get_session
from ..models import AIRequest
from ..schemas import AIResponseIn, AIRequestOut

router = APIRouter(prefix="/api", tags=["ai"])

@router.post("/ai_response")
def ai_response(body: AIResponseIn, session: Session = Depends(get_session)):
    req = session.get(AIRequest, body.request_id)
    if not req:
        raise HTTPException(404, "AI request not found")
    req.status = "completed"
    req.response_text = body.ai_text
    session.add(req)
    session.commit()
    return {"ok": True, "message": f"{(body.npc_name or 'NPC').replace('_',' ').title()}: {body.ai_text}",
            "request_id": body.request_id}

@router.get("/ai_request/{request_id}", response_model=AIRequestOut)
def get_ai_request(request_id: str, session: Session = Depends(get_session)):
    req = session.get(AIRequest, request_id)
    if not req:
        raise HTTPException(404, "AI request not found")
    return AIRequestOut(request_id=req.id, status=req.status, ai_text=req.response_text)