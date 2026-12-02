"""
Character sheet maths (no user-interface code).

Takes a saved character file (a dict) and works out everything the sheet
shows: modifiers, saving throws, skills, hit points, armor class, spell
numbers and so on.  DNDAutomate.py only has to draw the result.

CHECK AGAINST YOUR HANDBOOK (written from memory, the Equipment chapter was
not supplied): ARMOR below, and the Unarmored Defense formulas in
armor_class().  Armor class is shown as an estimate for that reason.
"""

import json
import re
from pathlib import Path

import equipment_data
from class_engine import CLASS_DATA
from class_rules import ALL_SKILLS, DECISIONS

ABILITIES = [("STR", "Strength"), ("DEX", "Dexterity"), ("CON", "Constitution"),
             ("INT", "Intelligence"), ("WIS", "Wisdom"), ("CHA", "Charisma")]

SKILL_ABILITY = {
    "Acrobatics": "DEX", "Animal Handling": "WIS", "Arcana": "INT",
    "Athletics": "STR", "Deception": "CHA", "History": "INT",
    "Insight": "WIS", "Intimidation": "CHA", "Investigation": "INT",
    "Medicine": "WIS", "Nature": "INT", "Perception": "WIS",
    "Performance": "CHA", "Persuasion": "CHA", "Religion": "INT",
    "Sleight of Hand": "DEX", "Stealth": "DEX", "Survival": "WIS",
}

# name: (base AC, adds Dex?, Dex limit or None) - built from equipment_data
ARMOR = {name: (row[1], row[2], row[3])
         for name, row in equipment_data.ARMOR_DATA.items()}


def modifier(score):
    return (score - 10) // 2


def signed(number):
    return f"+{number}" if number >= 0 else f"−{abs(number)}"


# ---------------------------------------------------------------------------
# Loading files
# ---------------------------------------------------------------------------

def list_characters(folder):
    """[(path, record or None)] newest first. record is None if unreadable."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(record, dict) or "ability_scores" not in record:
                record = None
        except (OSError, ValueError):
            record = None
        out.append((path, record))
    return out


def headline(record):
    """'Level 3 Dwarf Cleric (Light Domain)'."""
    sub = record.get("subclass")
    return (f"Level {record.get('level', '?')} {record.get('species', '')} "
            f"{record.get('class', '')}" + (f" ({sub})" if sub else "")).replace(
                "  ", " ")


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------

def _skills_in(value):
    """Every skill name found inside a value (string, list or dict)."""
    found = []
    if isinstance(value, str):
        if value in ALL_SKILLS:
            found.append(value)
    elif isinstance(value, (list, tuple)):
        for item in value:
            found += _skills_in(item)
    elif isinstance(value, dict):
        for item in value.values():
            found += _skills_in(item)
    return found


def skill_sources(record):
    """({skill: where it came from}, set of skills with Expertise)."""
    proficient = {}
    expertise = set()

    def add(skills, source):
        for skill in skills:
            proficient.setdefault(skill, source)

    choices = record.get("class_choices", {})
    cls = record.get("class", "")
    add(choices.get("skills", []), cls)
    add(choices.get("other_skills", []), "species or other")
    add(record.get("background_skills", []), record.get("background", "Background"))
    for spec in DECISIONS.get(cls, []):
        value = choices.get(spec["key"])
        if not value:
            continue
        if spec["type"] == "skills":
            add(value, cls)
        elif spec["type"] == "skill_tool" and isinstance(value, dict):
            add(_skills_in(value.get("skill")), cls)
        elif spec["type"] == "expertise":
            expertise.update(value)
    for key, value in record.get("species_choices", {}).items():
        add(_skills_in(value), record.get("species", "Species"))
    for feat in record.get("feats", []):
        feat_choices = feat.get("choices", {})
        for key, value in feat_choices.items():
            if key == "expertise":
                expertise.update(_skills_in(value))
            else:
                add(_skills_in(value), feat.get("feat", "Feat"))
    for skill in expertise:
        proficient.setdefault(skill, cls)
    return proficient, expertise


# ---------------------------------------------------------------------------
# Hit points, armor class
# ---------------------------------------------------------------------------

def max_hit_points(record):
    """Hit points. A "max_hp" saved in the file (rolled or set by hand) wins;
    otherwise the average: full die at level 1, then the average each level."""
    if isinstance(record.get("max_hp"), int) and record["max_hp"] > 0:
        return record["max_hp"]
    level = record.get("level", 1)
    die = record.get("hit_die", 8)
    con = modifier(record["ability_scores"].get("CON", 10))
    total = die + con + (level - 1) * (die // 2 + 1 + con)
    traits = record.get("species_details", {}).get("traits", [])
    if any(t.startswith("Dwarven Toughness") for t in traits):
        total += level
    for feat in record.get("feats", []):
        if feat.get("feat") == "Tough":
            total += 2 * level
    return max(total, level)


def _gear_text(record):
    if isinstance(record.get("inventory"), list):
        return ", ".join(i["name"] for i in record["inventory"]
                         if i.get("category") == "Armour"
                         and i.get("equipped", True))
    parts = []
    for key in ("class_equipment", "background_equipment"):
        entry = record.get(key) or {}
        parts.append(str(entry.get("items", "")))
    return ", ".join(parts)


def _worn_names(record):
    """Names of the armour and Shield you have equipped."""
    if isinstance(record.get("inventory"), list):
        return [i["name"] for i in record["inventory"]
                if i.get("category") == "Armour" and i.get("equipped", True)]
    # older characters: look in the starting equipment text
    gear = _gear_text(record)
    names = [n for n in ARMOR if n in gear]
    if "Studded Leather Armor" in names and gear.count("Leather Armor") == 1:
        names = [n for n in names if n != "Leather Armor"]
    if "Shield" in [g.strip() for g in gear.split(",")]:
        names.append("Shield")
    return names


def _magic_bonus(name):
    m = re.search(r"\+(\d+)", str(name))
    return int(m.group(1)) if m else 0


def armor_notes(record, name):
    """Plain-English warnings about wearing this armour (may be empty)."""
    info = equipment_data.armor(name)
    if not info:
        return []
    trained = equipment_data.armor_training(record, CLASS_DATA)
    out = []
    if info["category"] == "Shield":
        if "Shield" not in trained:
            out.append("Not trained with Shields: no AC bonus")
        return out
    if info["category"] not in trained:
        out.append(f"Not trained with {info['category']} armor: Disadvantage "
                   "on Strength and Dexterity D20 Tests, and you can't cast "
                   "spells")
    need = info["strength"]
    if need and record.get("ability_scores", {}).get("STR", 10) < need:
        out.append(f"Strength {need} needed: Speed is 10 feet lower")
    if info["stealth"]:
        out.append("Disadvantage on Stealth checks")
    return out


def armor_class(record):
    """(AC, explanation) from what you have equipped."""
    scores = record["ability_scores"]
    dex, con = modifier(scores.get("DEX", 10)), modifier(scores.get("CON", 10))
    wis, cha = modifier(scores.get("WIS", 10)), modifier(scores.get("CHA", 10))
    worn = _worn_names(record)
    body = next((n for n in worn if equipment_data.kind(n) == "armor"), None)
    shield = next((n for n in worn if equipment_data.kind(n) == "shield"),
                  None)
    trained = equipment_data.armor_training(record, CLASS_DATA)
    features = record.get("class_features", [])
    options = []
    if body:
        info = equipment_data.armor(body)
        bonus = min(dex, info["dex_cap"]) if (
            info["adds_dex"] and info["dex_cap"] is not None) else (
            dex if info["adds_dex"] else 0)
        options.append((info["ac"] + bonus + _magic_bonus(body), body))
    else:
        options.append((10 + dex, "no armor"))
        if "Unarmored Defense" in features:
            if record.get("class") == "Barbarian":
                options.append((10 + dex + con, "Unarmored Defense"))
            elif record.get("class") == "Monk" and not shield:
                options.append((10 + dex + wis, "Unarmored Defense"))
        if record.get("subclass") == "Draconic Sorcery" and record.get(
                "level", 1) >= 3:
            options.append((10 + dex + cha, "Draconic Resilience"))
    ac, why = max(options)
    if body and equipment_data.armor(body)["category"] not in trained:
        why += " (not trained!)"
    if shield:
        if "Shield" in trained:
            ac += 2 + _magic_bonus(shield)
            why += " + Shield"
        else:
            why += " (Shield gives nothing: not trained)"
    return ac, why


# ---------------------------------------------------------------------------
# The sheet
# ---------------------------------------------------------------------------

# Numbers the person can fix by hand (Edit stats screen). Ability scores are
# edited straight into the character; everything below is stored as an
# override (the exact number to show) or a bonus (added to the calculation).
STAT_TARGETS = (["Armor Class", "Initiative", "Speed", "Max HP",
                 "Proficiency Bonus", "Spell Save DC", "Spell Attack"]
                + [f"Save {a}" for a, _ in ABILITIES]
                + [f"Skill {s}" for s in ALL_SKILLS]
                + ["Passive Perception", "Passive Insight",
                   "Passive Investigation"])
BONUS_TARGETS = (["Armor Class", "Initiative", "Speed", "Max HP",
                  "Proficiency Bonus", "Spell Save DC", "Spell Attack",
                  "All saving throws", "All skills"]
                 + [f"Save {a}" for a, _ in ABILITIES]
                 + [f"Skill {s}" for s in ALL_SKILLS])


def adjustments(record):
    """{'overrides': {target: number}, 'bonuses': [{target, amount, note}]}"""
    adj = record.setdefault("adjustments", {})
    adj.setdefault("overrides", {})
    adj.setdefault("bonuses", [])
    return adj


def build_sheet(record):
    scores = record["ability_scores"]
    adj = record.get("adjustments") or {}
    overrides = adj.get("overrides", {})
    bonuses = adj.get("bonuses", [])
    info = {}   # target -> what the Edit stats screen shows

    def final(target, value, *also):
        """value plus bonuses; a manual override replaces the lot."""
        extra = sum(b["amount"] for b in bonuses
                    if b["target"] == target or b["target"] in also)
        calculated = value + extra
        info[target] = {"calculated": calculated, "bonus": extra,
                        "override": overrides.get(target)}
        return overrides[target] if target in overrides else calculated

    prof = final("Proficiency Bonus",
                 record.get("proficiency_bonus")
                 or 2 + (record.get("level", 1) - 1) // 4)
    saves = set(record.get("saving_throws", []))
    sheet = {"headline": headline(record), "prof": prof, "adjust_info": info}

    sheet["abilities"] = [
        {"abbr": a, "name": n, "score": scores.get(a, 10),
         "mod": modifier(scores.get(a, 10)),
         "save": final(f"Save {a}", modifier(scores.get(a, 10))
                       + (prof if a in saves else 0), "All saving throws"),
         "save_prof": a in saves}
        for a, n in ABILITIES]

    proficient, expertise = skill_sources(record)
    skills = []
    for skill in ALL_SKILLS:
        ability = SKILL_ABILITY[skill]
        mod = modifier(scores.get(ability, 10))
        level = 2 if skill in expertise else 1 if skill in proficient else 0
        skills.append({"name": skill, "ability": ability, "level": level,
                       "bonus": final(f"Skill {skill}", mod + prof * level,
                                      "All skills"),
                       "source": proficient.get(skill, "")})
    sheet["skills"] = skills
    bonus = {s["name"]: s["bonus"] for s in skills}
    sheet["passive_perception"] = final("Passive Perception",
                                        10 + bonus["Perception"])
    sheet["passive_insight"] = final("Passive Insight", 10 + bonus["Insight"])
    sheet["passive_investigation"] = final("Passive Investigation",
                                           10 + bonus["Investigation"])

    sheet["hp"] = final("Max HP", max_hit_points(record))
    sheet["hit_die"] = f"d{record.get('hit_die', 8)}"
    sheet["hp_note"] = ("set by you" if record.get("max_hp")
                        or "Max HP" in overrides
                        else f"average, {sheet['hit_die']} die")
    ac, sheet["ac_note"] = armor_class(record)
    sheet["ac"] = final("Armor Class", ac)
    if info["Armor Class"]["bonus"] or "Armor Class" in overrides:
        sheet["ac_note"] += (" (set by you)" if "Armor Class" in overrides
                             else f" {info['Armor Class']['bonus']:+d} bonus")
    sheet["speed"] = final("Speed", record.get("species_details", {}).get(
        "speed", 30))
    sheet["initiative"] = final("Initiative", modifier(scores.get("DEX", 10)))

    magic = record.get("spellcasting")
    if magic:
        mod = modifier(scores.get(magic["ability"], 10))
        sheet["spell"] = {"ability": magic["ability"], "mod": mod,
                          "dc": final("Spell Save DC", 8 + prof + mod),
                          "attack": final("Spell Attack", prof + mod),
                          "slots": magic["slots"]}
    return sheet


def class_feature_texts(record):
    """[(level, name, text)] class and subclass features up to your level."""
    cls = record.get("class")
    level = record.get("level", 1)
    info = CLASS_DATA.get(cls)
    if not info:
        return []
    out = [(f["level"], f["name"], f["text"]) for f in info["features"]
           if f["level"] <= level]
    sub = (info["subclasses"].get(record.get("subclass"))
           if record.get("subclass") else None)
    if sub:
        out += [(f["level"], f"{record['subclass']}: {f['name']}", f["text"])
                for f in sub["features"] if f["level"] <= level]
    return sorted(out, key=lambda row: row[0])


def proficiency_rows(record):
    """[(label, text)] armor, weapons, tools and so on (empty ones left out)."""
    cls = CLASS_DATA.get(record.get("class"), {})
    picked = record.get("class_choices", {})
    armor = cls.get("armor", "")
    weapons = cls.get("weapons", "")
    order = picked.get("divine_order") or picked.get("primal_order")
    if record.get("class") == "Cleric" and order == "Protector":
        armor += ", Heavy armor (Protector)"
        weapons += ", Martial weapons (Protector)"
    if record.get("class") == "Druid" and order == "Warden":
        armor += ", Medium armor (Warden)"
        weapons += ", Martial weapons (Warden)"
    tools = []
    fixed = cls.get("tools", "")
    if fixed and not fixed.startswith("Choose"):
        tools.append(fixed)
    for key, value in picked.items():
        if key.startswith("tool_proficiencies") and value:
            tools += value if isinstance(value, list) else [str(value)]
    if record.get("background_tool"):
        tools.append(record["background_tool"])
    for entry in record.get("feats", []):
        for key in ("tools", "instruments"):
            value = entry.get("choices", {}).get(key)
            if isinstance(value, list):
                tools += value
    languages = []
    for key, value in picked.items():
        if key.startswith("languages_") and isinstance(value, list):
            languages += value
    return [(label, text) for label, text in (
        ("Armor", armor.strip(", ")), ("Weapons", weapons.strip(", ")),
        ("Tools", ", ".join(dict.fromkeys(tools))),
        ("Weapon mastery", ", ".join(picked.get("weapon_mastery", []))),
        ("Languages", ", ".join(languages))) if text]