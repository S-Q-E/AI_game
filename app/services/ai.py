import uuid
from typing import Dict, Optional
from sqlmodel import Session
from ..models import AIRequest, Player, NPC, Location
from ..config import PUBLIC_BASE_URL

def _loc(session: Session, loc_id: int) -> Location:
    from sqlmodel import select
    return session.get(Location, loc_id)

def build_prompt(session: Session, player: Player, npc_name: str) -> str:
    # Персонифицированные роли
    loc = _loc(session, player.current_location)
    base = f"Player '{player.name}' is at '{loc.name}'."

    npc = npc_name.lower()
    if npc == "mysterious_stranger":
        return ("You are a mysterious stranger in a tavern. Give a subtle, cryptic hint about the 'Lost Amulet'. "
                "Use 1–2 sentences. " + base)
    if npc == "jeweler":
        return ("You are a meticulous jeweler at the Market. Appraisal tone, facets/settings, "
                "hint: east ruins hide value. Offer a trade. 1–2 sentences. " + base)
    if npc == "hunter":
        return ("You are a seasoned hunter by the forest. Tracking tips (trails, prints, wind), warn about bandits "
                "on the North Road. Hint that wolves stir near the ruins. 1–2 sentences. " + base)
    if npc == "oracle_of_shards":
        return ("Speak like a cryptic prophet. Imagery of glass shards and threads of fate. "
                "1–2 hints, no direct answers. 1–2 sentences. " + base)
    if npc == "archivist_rosh":
        return ("Strict librarian. Dry, with catalog references. Share facts, demand evidence. 1–2 sentences. " + base)
    if npc == "mara_lox":
        return ("Warm but dangerous port baroness. Manipulative. Offer 'services' at a price, hint at leverage. "
                "2 sentences. " + base)
    if npc == "whisper_broker":
        return ("You are a broker at the Whisper Market. Trade rumors for leads. Give a concrete lead in 1–2 sentences, "
                "tailored and practical. " + base)
    return (f"You are {npc_name} in a fantasy world. Be brief (1–2 sentences), immersive. " + base)

def create_ai_request(session: Session, player: Player, npc_name: str, prompt: str) -> Dict:
    req_id = str(uuid.uuid4())
    ai_req = AIRequest(id=req_id, player_id=player.id, npc_name=npc_name, prompt=prompt, status="pending")
    session.add(ai_req)
    session.commit()
    return {
        "required": True,
        "prompt": prompt,
        "request_id": req_id,
        "npc_name": npc_name,
        "callback_url": f"{PUBLIC_BASE_URL.rstrip('/')}/api/ai_response",
    }