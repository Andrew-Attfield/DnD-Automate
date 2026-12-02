"""Weapons and armour from the 2024 Player's Handbook equipment tables.

Everything here is plain data plus a few small lookups, so the rest of the
app can ask "what is Plate Armor?" without knowing where the numbers live.
"""
import re

# name: (category, melee/ranged, damage, properties, mastery, weight, cost)
WEAPON_DATA = {
    # Simple Melee
    "Club": ("Simple", "Melee", "1d4 Bludgeoning", "Light", "Slow", "2 lb.", "1 SP"),
    "Dagger": ("Simple", "Melee", "1d4 Piercing", "Finesse, Light, Thrown (range 20/60)", "Nick", "1 lb.", "2 GP"),
    "Greatclub": ("Simple", "Melee", "1d8 Bludgeoning", "Two-Handed", "Push", "10 lb.", "2 SP"),
    "Handaxe": ("Simple", "Melee", "1d6 Slashing", "Light, Thrown (range 20/60)", "Vex", "2 lb.", "5 GP"),
    "Javelin": ("Simple", "Melee", "1d6 Piercing", "Thrown (range 30/120)", "Slow", "2 lb.", "5 SP"),
    "Light Hammer": ("Simple", "Melee", "1d4 Bludgeoning", "Light, Thrown (range 20/60)", "Nick", "2 lb.", "2 GP"),
    "Mace": ("Simple", "Melee", "1d6 Bludgeoning", "", "Sap", "4 lb.", "5 GP"),
    "Quarterstaff": ("Simple", "Melee", "1d6 Bludgeoning", "Versatile (1d8)", "Topple", "4 lb.", "2 SP"),
    "Sickle": ("Simple", "Melee", "1d4 Slashing", "Light", "Nick", "2 lb.", "1 GP"),
    "Spear": ("Simple", "Melee", "1d6 Piercing", "Thrown (range 20/60), Versatile (1d8)", "Sap", "3 lb.", "1 GP"),
    # Simple Ranged
    "Dart": ("Simple", "Ranged", "1d4 Piercing", "Finesse, Thrown (range 20/60)", "Vex", "1/4 lb.", "5 CP"),
    "Light Crossbow": ("Simple", "Ranged", "1d8 Piercing", "Ammunition (range 80/320; Bolt), Loading, Two-Handed", "Slow", "5 lb.", "25 GP"),
    "Shortbow": ("Simple", "Ranged", "1d6 Piercing", "Ammunition (range 80/320; Arrow), Two-Handed", "Vex", "2 lb.", "25 GP"),
    "Sling": ("Simple", "Ranged", "1d4 Bludgeoning", "Ammunition (range 30/120; Bullet)", "Slow", "-", "1 SP"),
    # Martial Melee
    "Battleaxe": ("Martial", "Melee", "1d8 Slashing", "Versatile (1d10)", "Topple", "4 lb.", "10 GP"),
    "Flail": ("Martial", "Melee", "1d8 Bludgeoning", "", "Sap", "2 lb.", "10 GP"),
    "Glaive": ("Martial", "Melee", "1d10 Slashing", "Heavy, Reach, Two-Handed", "Graze", "6 lb.", "20 GP"),
    "Greataxe": ("Martial", "Melee", "1d12 Slashing", "Heavy, Two-Handed", "Cleave", "7 lb.", "30 GP"),
    "Greatsword": ("Martial", "Melee", "2d6 Slashing", "Heavy, Two-Handed", "Graze", "6 lb.", "50 GP"),
    "Halberd": ("Martial", "Melee", "1d10 Slashing", "Heavy, Reach, Two-Handed", "Cleave", "6 lb.", "20 GP"),
    "Lance": ("Martial", "Melee", "1d10 Piercing", "Heavy, Reach, Two-Handed (unless mounted)", "Topple", "6 lb.", "10 GP"),
    "Longsword": ("Martial", "Melee", "1d8 Slashing", "Versatile (1d10)", "Sap", "3 lb.", "15 GP"),
    "Maul": ("Martial", "Melee", "2d6 Bludgeoning", "Heavy, Two-Handed", "Topple", "10 lb.", "10 GP"),
    "Morningstar": ("Martial", "Melee", "1d8 Piercing", "", "Sap", "4 lb.", "15 GP"),
    "Pike": ("Martial", "Melee", "1d10 Piercing", "Heavy, Reach, Two-Handed", "Push", "18 lb.", "5 GP"),
    "Rapier": ("Martial", "Melee", "1d8 Piercing", "Finesse", "Vex", "2 lb.", "25 GP"),
    "Scimitar": ("Martial", "Melee", "1d6 Slashing", "Finesse, Light", "Nick", "3 lb.", "25 GP"),
    "Shortsword": ("Martial", "Melee", "1d6 Piercing", "Finesse, Light", "Vex", "2 lb.", "10 GP"),
    "Trident": ("Martial", "Melee", "1d8 Piercing", "Thrown (range 20/60), Versatile (1d10)", "Topple", "4 lb.", "5 GP"),
    "Warhammer": ("Martial", "Melee", "1d8 Bludgeoning", "Versatile (1d10)", "Push", "5 lb.", "15 GP"),
    "War Pick": ("Martial", "Melee", "1d8 Piercing", "Versatile (1d10)", "Sap", "2 lb.", "5 GP"),
    "Whip": ("Martial", "Melee", "1d4 Slashing", "Finesse, Reach", "Slow", "3 lb.", "2 GP"),
    # Martial Ranged
    "Blowgun": ("Martial", "Ranged", "1 Piercing", "Ammunition (range 25/100; Needle), Loading", "Vex", "1 lb.", "10 GP"),
    "Hand Crossbow": ("Martial", "Ranged", "1d6 Piercing", "Ammunition (range 30/120; Bolt), Light, Loading", "Vex", "3 lb.", "75 GP"),
    "Heavy Crossbow": ("Martial", "Ranged", "1d10 Piercing", "Ammunition (range 100/400; Bolt), Heavy, Loading, Two-Handed", "Push", "18 lb.", "50 GP"),
    "Longbow": ("Martial", "Ranged", "1d8 Piercing", "Ammunition (range 150/600; Arrow), Heavy, Two-Handed", "Slow", "2 lb.", "50 GP"),
    "Musket": ("Martial", "Ranged", "1d12 Piercing", "Ammunition (range 40/120; Bullet), Loading, Two-Handed", "Slow", "10 lb.", "500 GP"),
    "Pistol": ("Martial", "Ranged", "1d10 Piercing", "Ammunition (range 30/90; Bullet), Loading", "Vex", "3 lb.", "250 GP"),
}

# name: (category, base AC, adds Dex?, Dex cap or None, Strength needed or 0,
#        stealth disadvantage?, weight, cost, time to don / doff)
ARMOR_DATA = {
    "Padded Armor": ("Light", 11, True, None, 0, True, "8 lb.", "5 GP", "1 minute / 1 minute"),
    "Leather Armor": ("Light", 11, True, None, 0, False, "10 lb.", "10 GP", "1 minute / 1 minute"),
    "Studded Leather Armor": ("Light", 12, True, None, 0, False, "13 lb.", "45 GP", "1 minute / 1 minute"),
    "Hide Armor": ("Medium", 12, True, 2, 0, False, "12 lb.", "10 GP", "5 minutes / 1 minute"),
    "Chain Shirt": ("Medium", 13, True, 2, 0, False, "20 lb.", "50 GP", "5 minutes / 1 minute"),
    "Scale Mail": ("Medium", 14, True, 2, 0, True, "45 lb.", "50 GP", "5 minutes / 1 minute"),
    "Breastplate": ("Medium", 14, True, 2, 0, False, "20 lb.", "400 GP", "5 minutes / 1 minute"),
    "Half Plate Armor": ("Medium", 15, True, 2, 0, True, "40 lb.", "750 GP", "5 minutes / 1 minute"),
    "Ring Mail": ("Heavy", 14, False, None, 0, True, "40 lb.", "30 GP", "10 minutes / 5 minutes"),
    "Chain Mail": ("Heavy", 16, False, None, 13, True, "55 lb.", "75 GP", "10 minutes / 5 minutes"),
    "Splint Armor": ("Heavy", 17, False, None, 15, True, "60 lb.", "200 GP", "10 minutes / 5 minutes"),
    "Plate Armor": ("Heavy", 18, False, None, 15, True, "65 lb.", "1,500 GP", "10 minutes / 5 minutes"),
}
SHIELD_DATA = {"Shield": ("Shield", 2, "6 lb.", "10 GP", "Utilize action / Utilize action")}

ARMOR_TRAINING_RULES = (
    "Anyone can don armor or hold a Shield, but only those with training "
    "use them well. Wearing Light, Medium or Heavy armor without training "
    "gives you Disadvantage on any D20 Test that involves Strength or "
    "Dexterity, and you can't cast spells. You only get a Shield's AC bonus "
    "if you have training with it. You can wear one suit of armor and wield "
    "one Shield at a time.")

PROPERTY_TEXT = {
    "Ammunition": "Needs ammunition to make a ranged attack; each attack uses one piece. Recover half after a fight (1 minute).",
    "Finesse": "Use Strength or Dexterity (your choice) for the attack and damage rolls.",
    "Heavy": "Disadvantage on attacks if it's Melee and your Strength is under 13, or Ranged and your Dexterity is under 13.",
    "Light": "When you attack with a Light weapon you can make an extra attack with a different Light weapon as a Bonus Action (no ability modifier to its damage unless negative).",
    "Loading": "You can fire only one piece of ammunition per action, Bonus Action or Reaction, however many attacks you have.",
    "Range": "Two numbers: normal range and long range. Disadvantage beyond normal range; you can't attack beyond long range.",
    "Reach": "Adds 5 feet to your reach with it, including for Opportunity Attacks.",
    "Thrown": "You can throw it to make a ranged attack, drawing it as part of the attack.",
    "Two-Handed": "Needs two hands when you attack with it.",
    "Versatile": "One or two hands; the damage in parentheses is for two hands in melee.",
}


def _key(name):
    """Compare names loosely: any case, 'armour' or 'armor', no 's' mix-ups."""
    text = re.sub(r"[^a-z0-9+ ]", "", str(name).lower().replace("-", " "))
    return re.sub(r"\s+", " ", text.replace("armour", "armor")).strip()


_INDEX = {}
for _n in list(WEAPON_DATA) + list(ARMOR_DATA) + list(SHIELD_DATA):
    _INDEX[_key(_n)] = _n
for _alias, _n in (("plate", "Plate Armor"), ("leather", "Leather Armor"),
                   ("studded leather", "Studded Leather Armor"),
                   ("padded", "Padded Armor"), ("hide", "Hide Armor"),
                   ("half plate", "Half Plate Armor"),
                   ("splint", "Splint Armor"), ("warpick", "War Pick"),
                   ("crossbow light", "Light Crossbow"),
                   ("crossbow heavy", "Heavy Crossbow"),
                   ("crossbow hand", "Hand Crossbow")):
    _INDEX.setdefault(_key(_alias), _n)


def canonical(name):
    """The handbook's spelling of an item name, or None if it isn't listed."""
    return _INDEX.get(_key(name))


def base_name(name):
    """Handbook item behind a name, so 'Longsword +1' still finds Longsword."""
    found = canonical(name)
    if found:
        return found
    stripped = re.sub(r"\s*\+\d+\s*$|^\+\d+\s+", "", str(name)).strip()
    return canonical(stripped) if stripped != str(name) else None


def kind(name):
    """'weapon', 'armor', 'shield' or None."""
    name = base_name(name)
    if name in WEAPON_DATA:
        return "weapon"
    if name in ARMOR_DATA:
        return "armor"
    if name in SHIELD_DATA:
        return "shield"
    return None


def weapon(name):
    row = WEAPON_DATA.get(base_name(name))
    if not row:
        return None
    keys = ("category", "melee_ranged", "damage", "properties", "mastery",
            "weight", "cost")
    return dict(zip(keys, row))


def armor(name):
    name = base_name(name)
    if name in SHIELD_DATA:
        row = SHIELD_DATA[name]
        return {"category": "Shield", "ac": row[1], "adds_dex": False,
                "dex_cap": None, "strength": 0, "stealth": False,
                "weight": row[2], "cost": row[3], "don": row[4]}
    row = ARMOR_DATA.get(name)
    if not row:
        return None
    keys = ("category", "ac", "adds_dex", "dex_cap", "strength", "stealth",
            "weight", "cost", "don")
    return dict(zip(keys, row))


def armor_ac_text(name):
    info = armor(name)
    if not info:
        return ""
    if info["category"] == "Shield":
        return "+2 AC"
    text = f"AC {info['ac']}"
    if info["adds_dex"]:
        text += " + Dex" + (f" (max {info['dex_cap']})"
                            if info["dex_cap"] else "")
    return text


def names_by_group():
    """[(group title, [names])] for the 'pick an item' list."""
    groups = [("Armor", [n for n, r in ARMOR_DATA.items() if r[0] == "Light"]),
              ("", [n for n, r in ARMOR_DATA.items() if r[0] == "Medium"]),
              ("", [n for n, r in ARMOR_DATA.items() if r[0] == "Heavy"]),
              ("Shield", ["Shield"])]
    out = [("Armor and Shield", [n for g in groups for n in g[1]])]
    for cat in ("Simple", "Martial"):
        for mr in ("Melee", "Ranged"):
            out.append((f"{cat} {mr} weapons",
                        [n for n, r in WEAPON_DATA.items()
                         if r[0] == cat and r[1] == mr]))
    return out


def armor_training(record, class_data):
    """{'Light','Medium','Heavy','Shield'} you are trained with."""
    trained = set()
    info = class_data.get(record.get("class"), {})
    text = info.get("armor", "") or ""
    low = text.lower()
    if "all armor" in low:
        trained |= {"Light", "Medium", "Heavy"}
    for cat in ("Light", "Medium", "Heavy"):
        if re.search(r"\b" + cat.lower() + r"\b", low):
            trained.add(cat)
    if "shield" in low:
        trained.add("Shield")
    # a few features and feats add training
    choices = record.get("class_choices", {})
    order = choices.get("divine_order") or choices.get("primal_order")
    if record.get("class") == "Cleric" and order == "Protector":
        trained.add("Heavy")
    if record.get("class") == "Druid" and order == "Warden":
        trained |= {"Medium"}
    for entry in record.get("feats", []):
        feat = entry.get("feat")
        if feat == "Lightly Armored":
            trained |= {"Light", "Shield"}
        elif feat == "Moderately Armored":
            trained |= {"Medium", "Shield"}
        elif feat == "Heavily Armored":
            trained.add("Heavy")
    level = record.get("level", 1)
    sub = info.get("subclasses", {}).get(record.get("subclass"))
    if sub:
        for feat in sub.get("features", []):
            if feat["level"] > level:
                continue
            body = feat.get("text", "")
            for m in re.finditer(r"training with ([^.]*?armor)", body, re.I):
                part = m.group(1).lower()
                for cat in ("Light", "Medium", "Heavy"):
                    if cat.lower() in part:
                        trained.add(cat)
                if "shield" in body.lower()[m.start():m.end() + 30]:
                    trained.add("Shield")
    return trained