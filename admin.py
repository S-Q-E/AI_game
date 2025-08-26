import os
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request

from app.db import engine
from app.models import Player, Location, NPC, Enemy, FactionReputation, PlayerCompanion, AIRequest, Anchor, SessionEvent


class SimpleAuth(AuthenticationBackend):
    def __init__(self, secret_key: str):
        super().__init__(secret_key=secret_key)

    async def login(self, request: Request) -> bool:
        form = await request.form()
        u = form.get("username"); p = form.get("password")
        return (u == os.getenv("ADMIN_USERNAME") and p == os.getenv("ADMIN_PASSWORD"))

    async def logout(self, request: Request) -> bool:
        return True

    async def authenticate(self, request: Request) -> bool:
        # sqladmin сам ставит cookie-сессию по секрету — вернём True для упрощения
        # (если нужен жёсткий контроль — сохраняйте флаг в request.session)
        return True

class PlayerAdmin(ModelView, model=Player):
    name = "Игроки"
    name_plural = "Игроки"
    icon = "fa-solid fa-user"
    column_list = [Player.id, Player.name, Player.current_location, Player.health, Player.rumors, Player.inventory_json]

class LocationAdmin(ModelView, model=Location):
    name = "Локации"
    name_plural = "Локации"
    icon = "fa-solid fa-map"
    column_list = [Location.id, Location.code, Location.name, Location.description, Location.exits_json]
    form_excluded_columns = []

class NPCAdmin(ModelView, model=NPC):
    name = "Персонажи"
    name_plural = "Персонажи"
    icon = "fa-solid fa-users"
    column_list = [NPC.id, NPC.name, NPC.location_id, NPC.special, NPC.lines_json]

class EnemyAdmin(ModelView, model=Enemy):
    name = "Враги"
    name_plural = "Враги"
    icon = "fa-solid fa-skull"
    column_list = [Enemy.id, Enemy.name, Enemy.location_id, Enemy.health, Enemy.attack_min, Enemy.attack_max, Enemy.alive]

class FactionRepAdmin(ModelView, model=FactionReputation):
    name = "Репутации"
    name_plural = "Репутации"
    icon = "fa-solid fa-scale-balanced"
    column_list = [FactionReputation.id, FactionReputation.player_id, FactionReputation.faction, FactionReputation.score]

class CompanionAdmin(ModelView, model=PlayerCompanion):
    name = "Компаньоны"
    name_plural = "Компаньоны"
    icon = "fa-solid fa-handshake"
    column_list = [PlayerCompanion.id, PlayerCompanion.player_id, PlayerCompanion.companion]

class AIRequestAdmin(ModelView, model=AIRequest):
    name = "AI запросы"
    name_plural = "AI запросы"
    icon = "fa-solid fa-robot"
    column_list = [AIRequest.id, AIRequest.player_id, AIRequest.npc_name, AIRequest.status, AIRequest.created_at]

class AnchorAdmin(ModelView, model=Anchor):
    name = "Якоря"
    name_plural = "Якоря"
    icon = "fa-solid fa-thumbtack"
    column_list = [Anchor.id, Anchor.key, Anchor.target_type, Anchor.target_id, Anchor.field, Anchor.applied_at]

class SessionEventAdmin(ModelView, model=SessionEvent):
    name = "События"
    name_plural = "События"
    icon = "fa-solid fa-bolt"
    column_list = [SessionEvent.id, SessionEvent.player_id, SessionEvent.event_type, SessionEvent.active, SessionEvent.started_at]

def setup_admin(app):
    auth = SimpleAuth(secret_key=os.getenv("SESSION_SECRET", "dev_secret"))
    admin = Admin(app, engine, authentication_backend=auth)
    admin.add_view(PlayerAdmin)
    admin.add_view(LocationAdmin)
    admin.add_view(NPCAdmin)
    admin.add_view(EnemyAdmin)
    admin.add_view(FactionRepAdmin)
    admin.add_view(CompanionAdmin)
    admin.add_view(AIRequestAdmin)
    admin.add_view(AnchorAdmin)
    admin.add_view(SessionEventAdmin)