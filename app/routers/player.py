from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from ..db import get_session
from ..models import Player, Location
from ..schemas import PlayerOut, CreatePlayerIn

router = APIRouter(prefix="/api", tags=["player"])

@router.get("/player/{player_id}", response_model=PlayerOut)
def get_player(player_id: int, session: Session = Depends(get_session)):
    p = session.get(Player, player_id)
    if not p:
        raise HTTPException(404, "Player not found")
    loc = session.get(Location, p.current_location)
    return PlayerOut(id=p.id, name=p.name, current_location=p.current_location,
                     current_location_name=(loc.name if loc else str(p.current_location)),
                     health=p.health, inventory_json=p.inventory_json, rumors=p.rumors)

@router.post("/player", response_model=PlayerOut)
def create_player(body: CreatePlayerIn, session: Session = Depends(get_session)):
    p = Player(name=body.name, current_location=1, inventory_json=[], rumors=1)
    session.add(p); session.commit(); session.refresh(p)
    loc = session.get(Location, p.current_location)
    return PlayerOut(id=p.id, name=p.name, current_location=p.current_location,
                     current_location_name=(loc.name if loc else str(p.current_location)),
                     health=p.health, inventory_json=p.inventory_json, rumors=p.rumors)