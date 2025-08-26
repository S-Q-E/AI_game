from typing import Dict, Optional
from sqlmodel import Session, select
from ..models import Player, Location, NPC, Enemy
from ..schemas import AIRequestPayload
from .ai import build_prompt, create_ai_request
from .events import apply_look_overrides_for_storm, get_modified_exits_for_storm, start_session_event
from .companions import recruit_companion, pickpocket as svc_pickpocket, scout as svc_scout
from .factions import add_rep, get_all_rep
from .rumors import trade_for_hint

DIRECTION_ALIASES = {
    "n":"north","s":"south","e":"east","w":"west",
    "north":"north","south":"south","east":"east","west":"west",
    "up":"up","down":"down","u":"up","d":"down",
    "tavern":"tavern","out":"out","in":"in",
}

DIR_RU = {"north":"север","south":"юг","east":"восток","west":"запад","out":"наружу","in":"внутрь","up":"вверх","down":"вниз"}
NPC_RU = {
    "bard":"бард", "mysterious_stranger":"таинственный незнакомец", "jeweler":"ювелир",
    "hunter":"охотник", "oracle_of_shards":"оракул осколков", "archivist_rosh":"архивариус Рош",
    "mara_lox":"Мара Локс", "whisper_broker":"брокер шепотов", "nym":"Ним", "kyle":"Кайл",
}
ENEMY_RU = {"bandit":"бандит"}

def _loc(session: Session, loc_id: int) -> Location:
    return session.get(Location, loc_id)

def _npc_display(name: str, lang: str) -> str:
    return NPC_RU.get(name, name) if lang == "ru" else name

def _enemy_display(name: str, lang: str) -> str:
    return ENEMY_RU.get(name, name) if lang == "ru" else name

def parse_command(cmd: str) -> Dict[str,str]:
    c = cmd.strip()
    low = c.lower()
    if low in ("look","l"): return {"action":"look"}
    if low.startswith("go "): return {"action":"move","direction":low[3:].strip()}
    if low in DIRECTION_ALIASES: return {"action":"move","direction":low}
    if low.startswith("talk to "): return {"action":"talk","npc":c[8:].strip()}
    if low.startswith("talk "): return {"action":"talk","npc":c[5:].strip()}
    if low in ("inventory","i"): return {"action":"inventory"}
    if low.startswith("attack "): return {"action":"attack","target":c[7:].strip()}
    if low.startswith("pickpocket "): return {"action":"pickpocket","npc":c[11:].strip()}
    if low.startswith("scout "): return {"action":"scout","direction":c[6:].strip()}
    if low.startswith("recruit "): return {"action":"recruit","name":c[8:].strip()}
    if low == "reputation": return {"action":"reputation"}
    if low == "rumors": return {"action":"rumors"}
    if low.startswith("trade rumor"):
        topic = c.split(" ", 2)[2] if len(c.split())>2 else ""
        return {"action":"trade_rumor","topic":topic}
    if low == "session start": return {"action":"session_start"}
    if low.startswith("anchor "): return {"action":"anchor","raw":c[7:].strip()}
    return {"action":"unknown","raw":c}

def handle_movement(session: Session, player: Player, direction: str, lang: str) -> str:
    direction = DIRECTION_ALIASES.get(direction.strip().lower(), direction.strip().lower())
    loc = _loc(session, player.current_location)
    exits = get_modified_exits_for_storm(session, player, loc.exits_json or {})
    target_id = exits.get(direction)
    if not target_id:
        return "Туда не пройти." if lang == "ru" else "You cannot go that way."
    player.current_location = target_id
    session.add(player); session.commit()
    new_loc = _loc(session, target_id)
    if lang == "ru":
        dir_ru = DIR_RU.get(direction, direction)
        return f"Вы идёте на {dir_ru} в {new_loc.name}."
    return f"You move {direction} to {new_loc.name}."

def handle_look(session: Session, player: Player, lang: str) -> str:
    loc = _loc(session, player.current_location)
    exits = get_modified_exits_for_storm(session, player, loc.exits_json or {})
    if lang == "ru":
        exits_str = ", ".join(DIR_RU.get(k, k) for k in sorted(exits.keys())) if exits else "нет"
    else:
        exits_str = ", ".join(sorted(exits.keys())) if exits else "none"
    npcs = session.exec(select(NPC).where(NPC.location_id == loc.id)).all()
    enemies = session.exec(select(Enemy).where((Enemy.location_id == loc.id) & (Enemy.alive == True))).all()  # noqa: E712
    if lang == "ru":
        npc_names = ", ".join(_npc_display(n.name, "ru") for n in npcs) if npcs else "никого"
        enemy_names = ", ".join(_enemy_display(e.name, "ru") for e in enemies) if enemies else "нет"
        text = f"{loc.description}\nВыходы: {exits_str}\nВы видите: {npc_names}\nВраги: {enemy_names}"
        return apply_look_overrides_for_storm(session, player, text, lang="ru")
    npc_names = ", ".join(n.name for n in npcs) if npcs else "no one"
    enemy_names = ", ".join(e.name for e in enemies) if enemies else "none"
    text = f"{loc.description}\nExits: {exits_str}\nYou notice: {npc_names}\nHostiles: {enemy_names}"
    return apply_look_overrides_for_storm(session, player, text, lang="en")

def handle_talk(session: Session, player: Player, npc_name: str, lang: str) -> Dict:
    npc = session.exec(select(NPC).where(
        (NPC.location_id == player.current_location) & (NPC.name == npc_name.lower())
    )).first()
    if not npc:
        return {"result": f"Здесь нет '{npc_name}'."} if lang == "ru" else {"result": f"There is no one named '{npc_name}' here."}
    if npc.special:
        prompt = build_prompt(session, player, npc.name)
        ai_payload = create_ai_request(session, player, npc.name, prompt)
        if lang == "ru":
            return {"result": f"Вы подходите к { _npc_display(npc.name,'ru') }.", "ai_request": ai_payload}
        return {"result": f"You approach {npc.name.replace('_',' ')}.", "ai_request": ai_payload}
    import random
    line = random.choice(npc.lines_json) if npc.lines_json else ("Он молчит." if lang == "ru" else "They have nothing to say.")
    if lang == "ru":
        return {"result": f"Вы разговариваете с { _npc_display(npc.name,'ru') }. {line}"}
    return {"result": f"You talk to {npc.name}. {line}"}

def handle_attack(session: Session, player: Player, target_name: str, lang: str) -> str:
    enemy = session.exec(select(Enemy).where(
        (Enemy.location_id == player.current_location) & (Enemy.name == target_name.lower()) & (Enemy.alive == True)
    )).first()
    if not enemy:
        return "Здесь нет такого врага." if lang == "ru" else f"There is no enemy named '{target_name}' here."
    import random
    dmg_p = random.randint(6, 12)
    enemy.health -= dmg_p
    log = [f"Вы атакуете { _enemy_display(enemy.name,'ru') } на {dmg_p} ед. урона."] if lang == "ru" \
        else [f"You attack the {enemy.name} for {dmg_p} damage."]
    if enemy.health <= 0:
        enemy.alive = False
        add_rep(session, player.id, "dock_barons", +1)
        inv = player.inventory_json or []; inv.append("bandit_dagger")
        player.inventory_json = inv
        session.add(enemy); session.add(player); session.commit()
        log.append("Враг повержен. Вы находите bandit_dagger." if lang == "ru" else "The enemy falls. You loot a bandit_dagger.")
        return " ".join(log)
    dmg_e = random.randint(enemy.attack_min, enemy.attack_max)
    player.health -= dmg_e
    if player.health <= 0:
        player.health = 50; player.current_location = 1
        session.add(enemy); session.add(player); session.commit()
        log.append((f"{_enemy_display(enemy.name,'ru').capitalize()} бьёт в ответ на {dmg_e}. Вы падаете и приходите в себя в таверне.")
                   if lang == "ru" else (f"The {enemy.name} hits back for {dmg_e}. You collapse and awaken in the tavern."))
        return " ".join(log)
    session.add(enemy); session.add(player); session.commit()
    log.append((f"{_enemy_display(enemy.name,'ru').capitalize()} бьёт в ответ на {dmg_e}.") if lang == "ru" else (f"The {enemy.name} hits back for {dmg_e}."))
    return " ".join(log)

def handle_command(session: Session, player: Player, cmd: str, lang: str = "en") -> tuple[str, Optional[AIRequestPayload]]:
    parsed = parse_command(cmd)
    ai_payload = None
    result = ""

    if parsed["action"] == "look":
        result = handle_look(session, player, lang)

    elif parsed["action"] == "move":
        result = handle_movement(session, player, parsed.get("direction",""), lang)

    elif parsed["action"] == "talk":
        res = handle_talk(session, player, parsed.get("npc",""), lang)
        result = res["result"]
        if res.get("ai_request"):
            ai = res["ai_request"]
            ai_payload = AIRequestPayload(required=True, prompt=ai["prompt"], request_id=ai["request_id"],
                                          npc_name=ai["npc_name"], callback_url=ai["callback_url"])

    elif parsed["action"] == "inventory":
        inv = player.inventory_json or []
        result = ("Вы несёте: " + (", ".join(inv) if inv else "ничего")) if lang == "ru" \
              else ("You carry: " + (", ".join(inv) if inv else "nothing"))

    elif parsed["action"] == "attack":
        result = handle_attack(session, player, parsed.get("target",""), lang)

    elif parsed["action"] == "pickpocket":
        result = svc_pickpocket(session, player, parsed.get("npc",""))
        if "крадёте" in result:
            add_rep(session, player.id, "thieves_guild", +1)

    elif parsed["action"] == "scout":
        exits = (_loc(session, player.current_location).exits_json or {})
        exits = get_modified_exits_for_storm(session, player, exits)
        result = svc_scout(session, player, parsed.get("direction",""), exits)

    elif parsed["action"] == "recruit":
        result = recruit_companion(session, player, parsed.get("name",""))

    elif parsed["action"] == "reputation":
        rep = get_all_rep(session, player.id)
        if rep:
            result = ("Репутации: " + ", ".join(f"{k}:{v}" for k,v in rep.items())) if lang == "ru" \
                  else ("Reputation: " + ", ".join(f"{k}:{v}" for k,v in rep.items()))
        else:
            result = "У вас пока нет репутации." if lang == "ru" else "No reputations yet."

    elif parsed["action"] == "rumors":
        if lang == "ru":
            n = player.rumors or 0
            word = "слух" if n == 1 else ("слуха" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "слухов")
            result = f"У вас {n} {word}."
        else:
            result = f"You have {player.rumors} rumor(s)."

    elif parsed["action"] == "trade_rumor":
        topic = parsed.get("topic","").strip()
        out = trade_for_hint(session, player, topic or None)
        if isinstance(out, str):
            result = out
        else:
            result = out["result"]
            ai = out["ai_request"]
            ai_payload = AIRequestPayload(required=True, prompt=ai["prompt"], request_id=ai["request_id"],
                                          npc_name=ai["npc_name"], callback_url=ai["callback_url"])

    elif parsed["action"] == "session_start":
        result = start_session_event(session, player, lang)

    elif parsed["action"] == "anchor":
        result = "Админ: используйте панель /admin для правок описаний и реплик."

    else:
        result = "Я не понимаю эту команду." if lang == "ru" else "I don't understand that command."

    return result, ai_payload