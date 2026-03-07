from fastapi import APIRouter, HTTPException
from database import get_session
from models import Party, Inventory, Item, Hero
import crud

router = APIRouter(prefix="/parties", tags=["Parties"])


@router.post("/")
def create_party(name: str, user_id: int):
    with get_session() as db:
        party = Party(name=name, user_id=user_id, gold=0)
        db.add(party)
        db.commit()
        db.refresh(party)
        return party


@router.get("/{party_id}")
def get_party(party_id: int):
    with get_session() as db:
        party = db.query(Party).filter(Party.id == party_id).first()
        if not party:
            raise HTTPException(status_code=404, detail="Party not found")
        return party


@router.get("/user/{user_id}")
def get_user_parties(user_id: int):
    with get_session() as db:
        parties = db.query(Party).filter(Party.user_id == user_id).all()
        return parties


@router.post("/{party_id}/gold/add")
def add_gold(party_id: int, amount: int):
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    with get_session() as db:
        try:
            party = crud.add_gold(db, party_id, amount)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        return {"party_id": party_id, "gold": party.gold}


@router.post("/{party_id}/gold/spend")
def spend_gold(party_id: int, amount: int):
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    with get_session() as db:
        try:
            party = crud.spend_gold(db, party_id, amount)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return {"party_id": party_id, "gold": party.gold}


@router.post("/{party_id}/buy_item/{item_id}")
def buy_item(party_id: int, item_id: int):
    with get_session() as db:
        party = db.query(Party).filter(Party.id == party_id).first()
        if not party:
            raise HTTPException(status_code=404, detail="Party not found")

        item = db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")

        if party.gold < item.cost:
            raise HTTPException(
                status_code=400,
                detail=f"Not enough gold. Need {item.cost}, have {party.gold}",
            )

        party.gold -= item.cost

        inv_entry = (
            db.query(Inventory)
            .filter(
                Inventory.party_id == party_id,
                Inventory.item_id == item_id,
            )
            .first()
        )

        if inv_entry:
            inv_entry.quantity += 1
        else:
            inv_entry = Inventory(party_id=party_id, item_id=item_id, quantity=1)
            db.add(inv_entry)

        db.commit()
        db.refresh(party)
        return {
            "party_id": party_id,
            "gold": party.gold,
            "item": item.name,
            "quantity": inv_entry.quantity,
        }


@router.get("/{party_id}/inventory")
def get_inventory(party_id: int):
    with get_session() as db:
        party = db.query(Party).filter(Party.id == party_id).first()
        if not party:
            raise HTTPException(status_code=404, detail="Party not found")
        inventory = crud.get_party_inventory(db, party_id)
        return inventory


@router.post("/{party_id}/recruit/{hero_id}")
def recruit_hero(party_id: int, hero_id: int, cost: int = 0):
    with get_session() as db:
        if len(crud.get_party_heroes(db, party_id)) >= 5:
            raise HTTPException(status_code=400, detail="Party is full (max 5 heroes)")
        try:
            hero = crud.recruit_hero(db, party_id, hero_id, cost)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return hero

