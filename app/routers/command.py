from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session
from ..db import get_session
from ..models import Player, Location
from ..schemas import CommandRequest, CommandResponse, PlayerOut
from ..services.game import handle_command

router = APIRouter(prefix="/api", tags=["game"])

@router.post("/command", response_model=CommandResponse)
def command(body: CommandRequest, session: Session = Depends(get_session)):
    player = session.get(Player, body.player_id)
    if not player:
        raise HTTPException(404, "Player not found")
    result, ai_payload = handle_command(session, player, body.command, body.lang or "en")
    loc = session.get(Location, player.current_location)
    player_out = PlayerOut(
        id=player.id, name=player.name, current_location=player.current_location,
        current_location_name=(loc.name if loc else str(player.current_location)),
        health=player.health, inventory_json=player.inventory_json, rumors=player.rumors
    )
    return CommandResponse(result=result, player=player_out, ai_request=ai_payload)