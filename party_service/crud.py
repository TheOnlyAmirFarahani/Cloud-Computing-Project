from sqlalchemy.orm import Session
import logic
import models
import schemas


# USERS


def create_user(db: Session, user: schemas.UserCreate):
    db_user = models.User(
        username=user.username,
        password_hash=user.password,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user


def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()


# PARTIES


def create_party(db: Session, party: schemas.PartyCreate):
    db_party = models.Party(name=party.name, user_id=party.user_id, gold=0)

    db.add(db_party)
    db.commit()
    db.refresh(db_party)

    return db_party


def get_party(db: Session, party_id: int):
    return db.query(models.Party).filter(models.Party.id == party_id).first()


def get_user_parties(db: Session, user_id: int):
    return db.query(models.Party).filter(models.Party.user_id == user_id).all()


# HEROES


def create_hero(db: Session, hero: schemas.HeroCreate):
    db_hero = models.Hero(name=hero.name, party_id=hero.party_id)

    db.add(db_hero)
    db.commit()
    db.refresh(db_hero)

    return db_hero


def get_hero(db: Session, hero_id: int):
    return db.query(models.Hero).filter(models.Hero.id == hero_id).first()


def get_party_heroes(db: Session, party_id: int):
    return db.query(models.Hero).filter(models.Hero.party_id == party_id).all()


def recruit_hero(db: Session, party_id: int, hero_id: int, cost: int):
    party = get_party(db, party_id)
    if party.gold < cost:
        raise ValueError("Not enough gold")
    if len(get_party_heroes(db, party_id)) >= 5:
        raise ValueError("Party full")
    spend_gold(db, party_id, cost)
    hero = get_hero(db, hero_id)
    hero.party_id = party_id
    db.commit()
    db.refresh(hero)
    return hero


# HERO CLASS LEVEL


def add_class_level(db: Session, data: schemas.HeroClassLevelCreate):
    db_class = models.HeroClassLevel(
        hero_id=data.hero_id, class_name=data.class_name, level=1
    )

    db.add(db_class)
    db.commit()
    db.refresh(db_class)

    return db_class


def gain_experience(db, hero_id: int, xp: int):
    hero = db.query(models.Hero).filter(models.Hero.id == hero_id).first()
    if not hero:
        raise ValueError("Hero not found")

    hero.experience += xp

    # Check for level up
    while hero.experience >= logic.experience_needed(hero.level):
        level_up_hero(db, hero)

    db.commit()
    db.refresh(hero)
    return hero


def level_up_hero(db: Session, hero: models.Hero):
    if hero.level >= 20:
        return hero
    hero.level += 1

    hero.base_attack += 1
    hero.base_defense += 1
    hero.base_hp += 5
    hero.base_mana += 2

    hero.max_hp += 5
    hero.max_mana += 2

    logic.apply_class_bonus(hero)
    logic.detect_hybrid(hero)

    return hero


# ITEMS


def create_item(db: Session, item: schemas.ItemCreate):
    db_item = models.Item(
        name=item.name,
        cost=item.cost,
        hp_effect=item.hp_effect,
        mana_effect=item.mana_effect,
        revive=item.revive,
    )

    db.add(db_item)
    db.commit()
    db.refresh(db_item)

    return db_item


def get_items(db: Session):
    return db.query(models.Item).all()


def use_item(db: Session, hero_id: int, item_id: int):
    hero = db.query(models.Hero).filter(models.Hero.id == hero_id).first()
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if not hero or not item:
        raise ValueError("Hero or item not found")

    if item.revive:
        hero.is_alive = True
        hero.hp = hero.max_hp
        hero.mana = hero.max_mana
    else:
        if not hero.is_alive:
            raise ValueError("Hero is dead")
        hero.hp = min(hero.max_hp, hero.hp + (item.hp_effect or 0))
        hero.mana = min(hero.max_mana, hero.mana + (item.mana_effect or 0))

    db.commit()
    db.refresh(hero)
    return hero


# INVENTORY


def add_item_to_inventory(db: Session, inv: schemas.InventoryCreate):
    db_inv = models.Inventory(
        party_id=inv.party_id, item_id=inv.item_id, quantity=inv.quantity
    )

    db.add(db_inv)
    db.commit()
    db.refresh(db_inv)

    return db_inv


def get_party_inventory(db: Session, party_id: int):
    return (
        db.query(models.Inventory).filter(models.Inventory.party_id == party_id).all()
    )


# GOLD


def add_gold(db: Session, party_id: int, amount: int):
    party = db.query(models.Party).filter(models.Party.id == party_id).first()
    if not party:
        raise ValueError("Party not found")
    party.gold += amount
    db.commit()
    db.refresh(party)
    return party


def spend_gold(db: Session, party_id: int, amount: int):
    party = db.query(models.Party).filter(models.Party.id == party_id).first()
    if not party:
        raise ValueError("Party not found")
    if party.gold < amount:
        raise ValueError("Not enough gold")
    party.gold -= amount
    db.commit()
    db.refresh(party)
    return party
