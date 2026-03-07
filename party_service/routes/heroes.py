from fastapi import APIRouter, HTTPException
from database import get_session
from models import Hero, HeroClassLevel
import crud
import logic

router = APIRouter(prefix="/heroes", tags=["Heroes"])


@router.post("/")
def create_hero(name: str, party_id: int):
    with get_session() as db:
        hero = Hero(name=name, party_id=party_id)
        db.add(hero)
        db.commit()
        db.refresh(hero)
        return hero


@router.get("/{hero_id}")
def get_hero(hero_id: int):
    with get_session() as db:
        hero = db.query(Hero).filter(Hero.id == hero_id).first()
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")
        return hero


@router.get("/party/{party_id}")
def get_party_heroes(party_id: int):
    with get_session() as db:
        heroes = db.query(Hero).filter(Hero.party_id == party_id).all()
        return heroes


@router.post("/{hero_id}/class")
def add_or_level_class(hero_id: int, class_name: str):
    valid_classes = {"Order", "Chaos", "Warrior", "Mage"}
    if class_name not in valid_classes:
        raise HTTPException(
            status_code=400, detail=f"Invalid class. Must be one of: {valid_classes}"
        )

    with get_session() as db:
        hero = db.query(Hero).filter(Hero.id == hero_id).first()
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")

        existing = (
            db.query(HeroClassLevel)
            .filter(
                HeroClassLevel.hero_id == hero_id,
                HeroClassLevel.class_name == class_name,
            )
            .first()
        )

        if existing:
            existing.level += 1
        else:
            new_class = HeroClassLevel(hero_id=hero_id, class_name=class_name, level=1)
            db.add(new_class)

        db.commit()
        db.refresh(hero)

        logic.apply_class_bonus(hero)
        logic.detect_hybrid(hero)
        db.commit()
        db.refresh(hero)
        return hero


@router.post("/{hero_id}/levelup")
def level_up(hero_id: int, class_name: str):
    valid_classes = {"Order", "Chaos", "Warrior", "Mage"}
    if class_name not in valid_classes:
        raise HTTPException(
            status_code=400, detail=f"Invalid class. Must be one of: {valid_classes}"
        )

    with get_session() as db:
        hero = db.query(Hero).filter(Hero.id == hero_id).first()
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")
        if hero.level >= 20:
            raise HTTPException(
                status_code=400, detail="Hero is already at max level (20)"
            )

        needed = logic.experience_needed(hero.level)
        if hero.experience < needed:
            raise HTTPException(
                status_code=400,
                detail=f"Not enough experience. Need {needed}, have {hero.experience}",
            )

        hero.experience -= needed
        hero.level += 1

        hero.base_attack += 1
        hero.base_defense += 1
        hero.base_hp += 5
        hero.base_mana += 2

        existing = (
            db.query(HeroClassLevel)
            .filter(
                HeroClassLevel.hero_id == hero_id,
                HeroClassLevel.class_name == class_name,
            )
            .first()
        )
        if existing:
            existing.level += 1
        else:
            db.add(HeroClassLevel(hero_id=hero_id, class_name=class_name, level=1))

        db.commit()
        db.refresh(hero)

        logic.apply_class_bonus(hero)
        logic.detect_hybrid(hero)
        db.commit()
        db.refresh(hero)
        return hero


@router.post("/{hero_id}/xp")
def gain_xp(hero_id: int, amount: int):
    if amount <= 0:
        raise HTTPException(status_code=400, detail="XP amount must be positive")
    with get_session() as db:
        hero = crud.gain_experience(db, hero_id, amount)
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")
        return hero


@router.post("/{hero_id}/use_item/{item_id}")
def use_item(hero_id: int, item_id: int):
    with get_session() as db:
        try:
            hero = crud.use_item(db, hero_id, item_id)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return hero


@router.patch("/{hero_id}/alive")
def set_alive(hero_id: int, is_alive: bool):
    with get_session() as db:
        hero = db.query(Hero).filter(Hero.id == hero_id).first()
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")
        hero.is_alive = is_alive
        if not is_alive:
            hero.hp = 0
        db.commit()
        db.refresh(hero)
        return hero


@router.patch("/{hero_id}/stats")
def update_hero_stats(hero_id: int, hp: int = None, mana: int = None):
    with get_session() as db:
        hero = db.query(Hero).filter(Hero.id == hero_id).first()
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found")
        if hp is not None:
            hero.hp = max(0, min(hero.max_hp, hp))
            hero.is_alive = hero.hp > 0
        if mana is not None:
            hero.mana = max(0, min(hero.max_mana, mana))
        db.commit()
        db.refresh(hero)
        return hero
