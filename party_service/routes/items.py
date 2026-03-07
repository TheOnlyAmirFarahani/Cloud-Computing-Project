from fastapi import APIRouter, HTTPException
from database import get_session
from models import Item, Inventory
import crud

router = APIRouter(prefix="/items", tags=["Items"])


@router.post("/")
def create_item(
    name: str, cost: int, hp_effect: int = 0, mana_effect: int = 0, revive: bool = False
):
    with get_session() as db:
        item = Item(
            name=name,
            cost=cost,
            hp_effect=hp_effect,
            mana_effect=mana_effect,
            revive=revive,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item


@router.get("/")
def get_items():
    with get_session() as db:
        return db.query(Item).all()


@router.get("/{item_id}")
def get_item(item_id: int):
    with get_session() as db:
        item = db.query(Item).filter(Item.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")
        return item


@router.post("/use")
def use_item(hero_id: int, item_id: int, party_id: int):
    with get_session() as db:
        inv = (
            db.query(Inventory)
            .filter(
                Inventory.party_id == party_id,
                Inventory.item_id == item_id,
            )
            .first()
        )

        if not inv or inv.quantity < 1:
            raise HTTPException(status_code=400, detail="Item not in party inventory")

        try:
            hero = crud.use_item(db, hero_id, item_id)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        inv.quantity -= 1
        if inv.quantity == 0:
            db.delete(inv)

        db.commit()
        return hero
