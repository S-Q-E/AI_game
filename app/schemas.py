from typing import Optional, List, Literal
from pydantic import BaseModel, Field

class AIRequestPayload(BaseModel):
    required: bool
    prompt: Optional[str] = None
    request_id: Optional[str] = None
    npc_name: Optional[str] = None
    callback_url: Optional[str] = None

class PlayerOut(BaseModel):
    id: int
    name: str
    current_location: int
    current_location_name: str  # добавили
    health: int
    inventory_json: List[str]
    rumors: int

class CommandRequest(BaseModel):
    player_id: int
    command: str = Field(..., description="Команда игрока")
    lang: Optional[str] = Field(default="en", description="en|ru")

class CommandResponse(BaseModel):
    result: str
    player: PlayerOut
    ai_request: Optional[AIRequestPayload] = None

class AIResponseIn(BaseModel):
    request_id: str
    ai_text: str
    player_id: Optional[int] = None
    npc_name: Optional[str] = None

class AIRequestOut(BaseModel):
    request_id: str
    status: Literal["pending","completed","failed"]
    ai_text: Optional[str] = None

class CreatePlayerIn(BaseModel):
    name: str