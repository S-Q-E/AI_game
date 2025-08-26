from typing import List
from sqlmodel import Session
from ..models import Anchor, Location, NPC

def apply_anchor_location(session: Session, key: str, loc_id: int, new_description: str) -> str:
    loc = session.get(Location, loc_id)
    if not loc:
        return "Локация не найдена."
    loc.description = new_description
    session.add(loc)
    session.add(Anchor(key=key, target_type="location", target_id=loc_id, field="description", value_json=new_description))
    session.commit()
    return "Истина зафиксирована: описание локации переписано."

def apply_anchor_npc_lines(session: Session, key: str, npc_id: int, new_lines: List[str]) -> str:
    npc = session.get(NPC, npc_id)
    if not npc:
        return "NPC не найден."
    npc.lines_json = list(new_lines)
    session.add(npc)
    session.add(Anchor(key=key, target_type="npc", target_id=npc_id, field="lines_json", value_json=new_lines))
    session.commit()
    return "Истина зафиксирована: реплики NPC переписаны."