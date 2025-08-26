from sqlmodel import Session, select
from ..models import FactionReputation

def add_rep(session: Session, player_id: int, faction: str, delta: int):
    rec = session.exec(select(FactionReputation).where(
        (FactionReputation.player_id == player_id) & (FactionReputation.faction == faction)
    )).first()
    if not rec:
        rec = FactionReputation(player_id=player_id, faction=faction, score=0)
    rec.score += delta
    session.add(rec)
    session.commit()

def get_all_rep(session: Session, player_id: int) -> dict:
    rows = session.exec(select(FactionReputation).where(FactionReputation.player_id == player_id)).all()
    return {r.faction: r.score for r in rows}