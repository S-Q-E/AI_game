import random
from typing import Optional
from sqlmodel import Session, select
from ..models import PlayerCompanion, Player, NPC, Location


def has_companion(session: Session, player: Player, name: str) -> bool:
    rec = session.exec(select(PlayerCompanion).where(
        (PlayerCompanion.player_id == player.id) & (PlayerCompanion.companion == name.lower())
    )).first()
    return bool(rec)


def recruit_companion(session: Session, player: Player, name: str) -> str:
    name = name.lower()
    if has_companion(session, player, name):
        return f"{name.title()} уже с вами."
    session.add(PlayerCompanion(player_id=player.id, companion=name))
    session.commit()
    if name == "nym":
        return "Ним присоединился. Доступна команда: pickpocket <npc>."
    if name == "kyle":
        return "Кайл присоединился. Доступна команда: scout <direction>."
    return f"{name.title()} присоединился."


def pickpocket(session: Session, player: Player, npc_name: str) -> str:
    if not has_companion(session, player, "nym"):
        return "Нужен компаньон Ним для карманной кражи."
    npc = session.exec(select(NPC).where(
        (NPC.location_id == player.current_location) & (NPC.name == npc_name.lower())
    )).first()
    if not npc:
        return f"Здесь нет '{npc_name}'."
    # простой шанс
    success = random.random() < 0.55
    if success:
        item = "purse_of_coppers"
        inv = player.inventory_json or []
        inv.append(item)
        player.inventory_json = inv
        session.add(player)
        session.commit()
        return f"Вы ловко крадёте у {npc.name.replace('_', ' ')} {item}."
    else:
        # провал — позже: штраф репутации
        return f"Не вышло — {npc.name.replace('_', ' ')} замечает движение и отшатывается."


def scout(session: Session, player: Player, direction: str, exits: dict) -> str:
    if not has_companion(session, player, "kyle"):
        return "Нужен компаньон Кайл для разведки."
    d = direction.lower().strip()
    if d not in exits:
        return "Туда дороги нет."
    # базовая разведка
    return f"Кайл осматривает путь '{d}': следы свежие, на дороге могут быть бандиты. Порывы ветра усиливаются."