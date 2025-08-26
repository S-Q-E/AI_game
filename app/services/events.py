import random
from typing import Dict
from sqlmodel import Session, select
from ..models import SessionEvent, Player

STORM_CHANCE = 0.35

def start_session_event(session: Session, player: Player, lang: str = "en") -> str:
    if random.random() <= STORM_CHANCE:
        ev = SessionEvent(player_id=player.id, event_type="minor_storm", data_json={"wind":"gusty"}, active=True)
        session.add(ev); session.commit()
        return "Надвигается малая буря. Порывы ветра меняют знакомые тропы." if lang == "ru" \
             else "A minor storm approaches. Gusts shift familiar paths."
    return "Погода спокойная." if lang == "ru" else "The weather is calm."

def get_active_event(session: Session, player: Player, event_type: str) -> SessionEvent | None:
    return session.exec(select(SessionEvent).where(
        (SessionEvent.player_id == player.id) & (SessionEvent.event_type == event_type) & (SessionEvent.active == True)  # noqa: E712
    )).first()

def apply_look_overrides_for_storm(session: Session, player: Player, text: str, lang: str) -> str:
    ev = get_active_event(session, player, "minor_storm")
    if not ev:
        return text
    return (text + "\nМалая буря воет. Песок хлещет, вывески скрипят. Некоторые пути будто сместились.") if lang == "ru" \
         else (text + "\nA minor storm howls. Sand stings and signs creak. Some paths seem shifted.")

def get_modified_exits_for_storm(session: Session, player: Player, exits: Dict[str, int]) -> Dict[str, int]:
    ev = get_active_event(session, player, "minor_storm")
    if not ev:
        return exits
    new_exits = dict(exits)
    if "east" in new_exits:
        new_exits.pop("east")
    new_exits.setdefault("south", new_exits.get("south", None) or new_exits.get("out", None) or 2)
    return {k: v for k, v in new_exits.items() if v}