from sqlmodel import Session, select
from .models import Location, NPC, Enemy, Player

def seed(session: Session):
    if session.exec(select(Location)).first():
        return
    tavern = Location(id=1, code="tavern", name="Таверна «Золочёный Грифон»",
                      description="Тёплая, тускло освещённая таверна, наполненная разговорами и ароматом пряного эля.",
                      exits_json={"south":2, "out":2})
    square = Location(id=2, code="square", name="Городская площадь",
                      description="Шумное сердце Ател. Ларьки, фонари и шёпот далёкой музыки.",
                      exits_json={"north":1, "east":3, "tavern":1, "south":4})
    north_road = Location(id=3, code="north_road", name="Северная дорога",
                          description="Тихая дорога к холмам и тёмной линии леса.",
                          exits_json={"west":2})
    whisper_market = Location(id=4, code="whisper_market", name="Рынок Шепотов",
                              description="Переулок вуалей и намёков. Здесь секреты весят как монеты.",
                              exits_json={"north":2})
    session.add_all([tavern, square, north_road, whisper_market]); session.commit()

    npcs = [
        NPC(name="bard", location_id=1, special=False, lines_json=[
            "Песни помнят то, что люди забывают.",
            "Монета за напев, слух за куплет."
        ]),
        NPC(name="mysterious_stranger", location_id=1, special=True),
        NPC(name="jeweler", location_id=2, special=True),
        NPC(name="oracle_of_shards", location_id=2, special=True),
        NPC(name="archivist_rosh", location_id=4, special=True),
        NPC(name="mara_lox", location_id=4, special=True),
        NPC(name="hunter", location_id=3, special=True),
        NPC(name="whisper_broker", location_id=4, special=True),
        NPC(name="nym", location_id=2, special=False, lines_json=["Ним ухмыляется и косится на ваши кошели."]),
        NPC(name="kyle", location_id=3, special=False, lines_json=["Кайл ведёт взглядом горизонт — молчалив и собран."]),
    ]
    session.add_all(npcs); session.commit()

    session.add(Enemy(name="bandit", location_id=3, health=32, attack_min=2, attack_max=7, alive=True)); session.commit()
    session.add(Player(name="Арин", current_location=1, inventory_json=[], rumors=1)); session.commit()