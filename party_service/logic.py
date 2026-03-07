import models


def experience_needed(level: int) -> int:
    i = level + 1
    return 500 + 75 * i + 20 * i**2


def apply_class_bonus(hero: models.Hero):
    classes = class_levels_to_dict(hero)
    hero.attack = hero.base_attack
    hero.defense = hero.base_defense
    hero.hp = hero.base_hp
    hero.mana = hero.base_mana

    for cls, lvl in classes.items():
        if cls == "Order":
            hero.mana += lvl * 5
            hero.defense += lvl * 2
        elif cls == "Chaos":
            hero.attack += lvl * 3
            hero.hp += lvl * 5
        elif cls == "Warrior":
            hero.attack += lvl * 2
            hero.defense += lvl * 3
        elif cls == "Mage":
            hero.mana += lvl * 5
            hero.attack += lvl * 1


def detect_hybrid(hero: models.Hero):
    if hero.hybrid_class != "None":
        return
    classes = class_levels_to_dict(hero)
    maxed_classes = [cls for cls, lvl in classes.items() if lvl >= 5]
    if len(maxed_classes) >= 2:
        hero.hybrid_class = determine_hybrid(maxed_classes[:2])


def determine_hybrid(maxed_classes: list[str]) -> str:
    if len(maxed_classes) < 2:
        return "None"

    hybrid_table = {
        frozenset(["Order", "Order"]): "Priest",
        frozenset(["Order", "Chaos"]): "Heretic",
        frozenset(["Order", "Warrior"]): "Paladin",
        frozenset(["Order", "Mage"]): "Prophet",
        frozenset(["Chaos", "Chaos"]): "Invoker",
        frozenset(["Chaos", "Warrior"]): "Rogue",
        frozenset(["Chaos", "Mage"]): "Sorcerer",
        frozenset(["Warrior", "Warrior"]): "Knight",
        frozenset(["Warrior", "Mage"]): "Warlock",
        frozenset(["Mage", "Mage"]): "Wizard",
    }

    return hybrid_table.get(frozenset(maxed_classes[:2]), "None")


def class_levels_to_dict(hero: models.Hero) -> dict:
    return {hc.class_name: hc.level for hc in hero.class_levels}
