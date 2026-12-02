"""
Class rules engine (no user-interface code).

Reads classes.json and class_rules.py and answers questions such as "how many
cantrips does a level 7 Bard know?" or "which spells does a Life Domain Cleric
always have prepared?".  DNDAutomate.py builds its screens from these answers.
"""

import json
import re
from pathlib import Path

from class_rules import (
    ABILITY_ABBR, ARCANUM_LEVELS, CLASS_ALWAYS_PREPARED, DECISIONS,
    MASTERY_POOLS, SPELLCASTING_ABILITY, SUBCLASS_BONUS_SPELLS,
    SUBCLASS_LEVEL, SUBCLASS_SPELL_CASTERS, WEAPONS, WILD_SHAPE_FORMS,
)

CLASSES_FILE = Path(__file__).resolve().parent / "classes.json"


def load_classes():
    try:
        return json.loads(CLASSES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


CLASS_DATA = load_classes()


def class_saves(cls):
    """['STR', 'CON'] for a class (empty if unknown)."""
    info = CLASS_DATA.get(cls)
    if not info:
        return []
    return [ABILITY_ABBR[s] for s in info["saves"] if s in ABILITY_ABBR]


def class_row(cls, level):
    return CLASS_DATA[cls]["table"][level - 1]


def asi_levels(cls):
    return [r["level"] for r in CLASS_DATA[cls]["table"]
            if "Ability Score Improvement" in r["features"]]


def subclass_names(cls):
    return list(CLASS_DATA[cls]["subclasses"])


def sub_info(cls, sub):
    return CLASS_DATA[cls]["subclasses"].get(sub) if sub else None


def first_sentence(text, limit=170):
    text = (text or "").strip().split("\n\n")[0]
    cut = text.find(". ")
    if 0 < cut < limit:
        return text[:cut + 1]
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def sub_always_prepared(cls, sub, level, land=None):
    """Spells a subclass always has prepared at this level (in order).

    Some subclasses (Circle of the Land) have one spell table per land; only
    the table for the chosen `land` counts."""
    info = sub_info(cls, sub)
    names = []
    if info and level >= SUBCLASS_LEVEL:
        tables = info.get("always_prepared", {})
        for title, table in tables.items():
            if len(tables) > 1 and title.split()[0] != land:
                continue
            for gained_at, spells in sorted(table.items(),
                                            key=lambda kv: int(kv[0])):
                if int(gained_at) <= level:
                    for spell in spells:
                        if spell not in names:
                            names.append(spell)
        for spell in SUBCLASS_BONUS_SPELLS.get(sub, []):
            if spell not in names:
                names.append(spell)
    return names


def class_always_prepared(cls, level):
    return list(CLASS_ALWAYS_PREPARED.get(cls, []))


def third_caster_row(cls, sub, level):
    """{'prepared': n, 'slots': {'1': 2, ...}} for Eldritch Knight and
    Arcane Trickster, or None."""
    info = sub_info(cls, sub)
    if not info or sub not in SUBCLASS_SPELL_CASTERS or level < SUBCLASS_LEVEL:
        return None
    for feature in info["features"]:
        for table in feature.get("tables", []):
            rows = table["rows"]
            if len(rows) < 3:
                continue
            header = rows[1]
            for row in rows[2:]:
                if row[0].isdigit() and int(row[0]) == level:
                    slots = {}
                    for number, value in zip(header[2:], row[2:]):
                        slots[number] = int(value) if value.isdigit() else 0
                    return {"prepared": int(row[1]), "slots": slots}
    return None


def spell_profile(cls, sub, level, order=None):
    """What spellcasting the character has at this level, or None.

    kind is "wizard" (spellbook) or "prepared".  `cantrips` is how many
    cantrips to choose (not counting fixed_cantrips you simply get)."""
    row = class_row(cls, level)
    if "Prepared Spells" in row or "Cantrips" in row:
        slots = {k: v for k, v in row.get("slots", {}).items() if v}
        if cls == "Warlock":
            max_level = int(row.get("Slot Level", 1))
            slots = {str(max_level): row.get("Spell Slots", 0)}
        else:
            max_level = max([int(k) for k in slots], default=0)
        cantrips = row.get("Cantrips", 0)
        if ((cls == "Cleric" and order == "Thaumaturge")
                or (cls == "Druid" and order == "Magician")):
            cantrips += 1
        return {"kind": "wizard" if cls == "Wizard" else "prepared",
                "list_class": cls, "label": cls, "cantrips": cantrips,
                "prepared": row.get("Prepared Spells", 0),
                "max_level": max_level, "slots": slots,
                "fixed_cantrips": [],
                "ability": SPELLCASTING_ABILITY.get(cls, "INT"),
                "spellbook": 6 + 2 * (level - 1) if cls == "Wizard" else 0}
    cfg = SUBCLASS_SPELL_CASTERS.get(sub)
    if cfg and cfg["class"] == cls:
        third = third_caster_row(cls, sub, level)
        if third:
            slots = {k: v for k, v in third["slots"].items() if v}
            cantrips = cfg["cantrips"] + (
                1 if level >= cfg["cantrip_bonus_at"] else 0)
            return {"kind": "prepared", "list_class": cfg["list"],
                    "label": sub, "cantrips": cantrips,
                    "prepared": third["prepared"],
                    "max_level": max([int(k) for k in slots], default=0),
                    "slots": slots, "fixed_cantrips": list(cfg["fixed_cantrips"]),
                    "ability": SPELLCASTING_ABILITY[sub], "spellbook": 0}
    return None


def spell_list(list_class, spell_level):
    return list(CLASS_DATA.get(list_class, {}).get("spell_list", {})
                .get(str(spell_level), []))


def count_of(spec, level, cls):
    count = spec.get("count", 1)
    if isinstance(count, int):
        return count
    if "table" in count:
        return class_row(cls, level).get(count["table"], count.get("default", 1))
    total = 0
    for gained_at, amount in sorted(count["steps"].items()):
        if level >= gained_at:
            total = amount
    return total


def decisions_for(cls, sub, level):
    """The decisions that apply to this class/subclass at this level."""
    out = []
    for spec in DECISIONS.get(cls, []):
        if spec["level"] > level:
            continue
        needs = spec.get("sub")
        if needs and not (sub == needs and level >= SUBCLASS_LEVEL):
            continue
        out.append(spec)
    return out


def feature_cards(cls, feature, sub=None):
    """[(id, heading, [text])] for a feature that says 'choose one of these'."""
    info = CLASS_DATA[cls]
    source = info["subclasses"][sub]["features"] if sub else info["features"]
    found = next((f for f in source if f["name"] == feature), None)
    options = []
    if found:
        for para in found["text"].split("\n\n")[1:]:
            match = re.match(r"^([A-Z][A-Za-z’' -]{2,40})\. (.+)$", para, re.S)
            if match:
                options.append((match.group(1), match.group(1),
                                [match.group(2)]))
    return options


def weapon_pool(cls):
    mode = MASTERY_POOLS.get(cls, "any")
    out = []
    for name, (category, kind, _, props, _) in WEAPONS.items():
        if mode == "melee" and kind != "Melee":
            continue
        if (mode == "light_or_finesse" and category == "Martial"
                and "Finesse" not in props and "Light" not in props):
            continue
        out.append(name)
    return out


def class_capabilities(cls, sub, level, order=None):
    """Training and features that feat prerequisites ask about."""
    caps = set()
    armor = CLASS_DATA[cls]["armor"]
    for word, cap in (("Light", "Light Armor Training"),
                      ("Medium", "Medium Armor Training"),
                      ("Heavy", "Heavy Armor Training"),
                      ("Shields", "Shield Training")):
        if word in armor:
            caps.add(cap)
    if cls == "Cleric" and order == "Protector":
        caps.add("Heavy Armor Training")
    if cls == "Druid" and order == "Warden":
        caps.add("Medium Armor Training")
    if sub == "College of Valor" and level >= SUBCLASS_LEVEL:
        caps |= {"Medium Armor Training", "Shield Training"}
    names = {name for row in CLASS_DATA[cls]["table"] if row["level"] <= level
             for name in row["features"]}
    if "Spellcasting" in names or (sub in SUBCLASS_SPELL_CASTERS
                                   and level >= SUBCLASS_LEVEL):
        caps |= {"Spellcasting Feature", "Spellcasting or Pact Magic Feature"}
    if "Pact Magic" in names:
        caps.add("Spellcasting or Pact Magic Feature")
    if "Fighting Style" in names:
        caps.add("Fighting Style Feature")
    return caps


def class_feature_names(cls, sub, level):
    """Feature names up to this level, with the subclass filled in."""
    info = CLASS_DATA[cls]
    sub_features = sub_info(cls, sub)["features"] if sub_info(cls, sub) else []
    names = []

    def add(name):
        if name not in names:
            names.append(name)

    for row in info["table"]:
        if row["level"] > level:
            break
        for name in row["features"]:
            if name == "Subclass feature":
                for feature in sub_features:
                    if feature["level"] == row["level"]:
                        add(f"{sub}: {feature['name']}")
            elif name.endswith(" Subclass"):
                if sub:
                    add(sub)
                    for feature in sub_features:
                        if feature["level"] == row["level"]:
                            add(f"{sub}: {feature['name']}")
                else:
                    add(name)
            else:
                add(name)
    return names


def option_summary(option):
    bits = []
    if option.get("cost"):
        bits.append("Cost: " + option["cost"])
    if option.get("prerequisite"):
        bits.append("Needs: " + option["prerequisite"])
    first = first_sentence(option.get("text", ""), 110)
    if first:
        bits.append(first)
    return " | ".join(bits)


def invocation_prereq(option):
    """(minimum level, [invocation names needed], cantrip requirement)."""
    text = option.get("prerequisite") or ""
    level = 0
    match = re.search(r"Level (\d+)\+", text)
    if match:
        level = int(match.group(1))
    needs = re.findall(r"([A-Z][\w’' ]+?) Invocation", text)
    cantrip = None
    if "Cantrip That Deals Damage via an Attack Roll" in text:
        cantrip = "attack_roll"
    elif "Cantrip That Deals Damage" in text:
        cantrip = "damage"
    return level, [n.strip() for n in needs], cantrip


def wild_shape_forms(level):
    """(forms known, max CR as text, can fly) for a Druid of this level."""
    best = (4, "1/4", False)
    for gained_at, row in sorted(WILD_SHAPE_FORMS.items()):
        if level >= gained_at:
            best = row
    return best


def arcanum_slots(level):
    """[(warlock level, spell level)] of Mystic Arcanum picks at this level."""
    return [(lv, sl) for lv, sl in sorted(ARCANUM_LEVELS.items()) if level >= lv]


def recommended_spells(cls, sub, kind, pool):
    """Spells the handbook recommends for new characters, limited to `pool`.

    kind is "cantrips", "prepared" or "spellbook"."""
    sources = [f for f in CLASS_DATA[cls]["features"]
               if f["name"] in ("Spellcasting", "Pact Magic")]
    info = sub_info(cls, sub)
    if info and sub in SUBCLASS_SPELL_CASTERS:
        sources += [f for f in info["features"] if f["name"] == "Spellcasting"]
    found = []
    for feature in sources:
        for para in feature["text"].split("\n\n"):
            match = re.search(r"([^.]*?) (?:is|are) recommended", para)
            if not match:
                continue
            lower = para.lower()
            if "cantrip" in lower and "level 1" not in lower:
                para_kind = "cantrips"
            elif cls == "Wizard" and "six level 1" in lower:
                para_kind = "spellbook"
            else:
                para_kind = "prepared"
            if para_kind != kind:
                continue
            sentence = match.group(1)
            for name in pool:
                if (re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)",
                              sentence) and name not in found):
                    found.append(name)
    return found