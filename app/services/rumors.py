from sqlmodel import Session
from ..models import Player
from .ai import build_prompt, create_ai_request

def add_rumors(session: Session, player: Player, amount: int):
    player.rumors = max(0, (player.rumors or 0) + amount)
    session.add(player)
    session.commit()

def trade_for_hint(session: Session, player: Player, topic: str | None = None) -> dict | str:
    if (player.rumors or 0) <= 0:
        return "Не хватает слухов. Добывайте слухи, выполняя задания или рискуя."
    player.rumors -= 1
    session.add(player)
    session.commit()
    # Сформируем AI-запрос от имени брокера шепотов
    p = build_prompt(session, player, "whisper_broker")
    if topic:
        p += f" Focus the lead on the topic: {topic}."
    ai_payload = create_ai_request(session, player, "whisper_broker", p)
    return {"result": "Вы расплачиваетесь слухом за наводку.", "ai_request": ai_payload}