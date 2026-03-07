from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)

    parties = relationship("Party", back_populates="user", cascade="all, delete")


class Party(Base):
    __tablename__ = "parties"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    gold = Column(Integer, default=0)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    user = relationship("User", back_populates="parties")
    heroes = relationship("Hero", back_populates="party", cascade="all, delete")
    inventory = relationship("Inventory", back_populates="party", cascade="all, delete")


class Hero(Base):
    __tablename__ = "heroes"

    id = Column(Integer, primary_key=True, autoincrement=True)

    name = Column(String, nullable=False)

    level = Column(Integer, default=1)
    experience = Column(Integer, default=0)

    attack = Column(Integer, default=5)
    defense = Column(Integer, default=5)
    hp = Column(Integer, default=100)
    mana = Column(Integer, default=50)

    base_attack = Column(Integer, default=5)
    base_defense = Column(Integer, default=5)
    base_hp = Column(Integer, default=100)
    base_mana = Column(Integer, default=50)

    max_hp = Column(Integer, default=100)
    max_mana = Column(Integer, default=50)

    specialization = Column(String, default="None")
    growth_attack = Column(Integer, default=0)
    growth_defense = Column(Integer, default=0)
    growth_hp = Column(Integer, default=0)
    growth_mana = Column(Integer, default=0)
    special_ability = Column(String, default="None")

    hybrid_class = Column(String, default="None", nullable=True)

    is_alive = Column(Boolean, default=True)

    party_id = Column(Integer, ForeignKey("parties.id"), nullable=False)

    party = relationship("Party", back_populates="heroes")
    class_levels = relationship(
        "HeroClassLevel", back_populates="hero", cascade="all, delete"
    )


class HeroClassLevel(Base):
    __tablename__ = "hero_class_levels"
    __table_args__ = (UniqueConstraint("hero_id", "class_name", name="uq_hero_class"),)
    id = Column(Integer, primary_key=True, autoincrement=True)

    hero_id = Column(Integer, ForeignKey("heroes.id"), nullable=False)

    class_name = Column(String, nullable=False)
    level = Column(Integer, default=0)

    hero = relationship("Hero", back_populates="class_levels")


class Item(Base):
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, autoincrement=True)

    name = Column(String, unique=True, nullable=False)
    cost = Column(Integer, nullable=False)

    hp_effect = Column(Integer, default=0)
    mana_effect = Column(Integer, default=0)

    revive = Column(Boolean, default=False)

    inventory = relationship("Inventory", back_populates="item")


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, autoincrement=True)

    party_id = Column(Integer, ForeignKey("parties.id"), nullable=False)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)

    quantity = Column(Integer, default=0)

    party = relationship("Party", back_populates="inventory")
    item = relationship("Item", back_populates="inventory")
