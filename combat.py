"""
Combat options (no user-interface code).

Works out, for a saved character, what they can do on their turn under each
of the three turn parts: Movement, Action and Bonus Action.  Every option says
what to tell the player to roll, and whether a "did you hit?" question and a
damage roll follow.  DNDAutomate.py only has to draw it.

An option is a dict:
    name      what the button says
    group     heading it is listed under
    summary   one line shown in the list
    intro     what the player is told first (what to roll, or what happens)
    detail    [paragraphs] rules text behind a Details button
    gate      None, or {"question", "yes", "maybe", "no"} (did you hit?)
    damage    None, or "Roll 1d6 + 1 Bludgeoning damage." (shown after a hit)

CHECK AGAINST YOUR HANDBOOK (written from memory, those chapters were not
supplied): STANDARD_ACTIONS and MOVEMENT_OPTIONS below.
"""

import re

from character_sheet import SKILL_ABILITY, modifier, signed
from class_engine import CLASS_DATA, class_row
from class_rules import ALL_SKILLS, MASTERY_TEXT, WEAPONS

TURN_PARTS = ["Movement", "Action", "Bonus Action"]

ABILITY_NAMES = {"Strength": "STR", "Dexterity": "DEX", "Constitution": "CON",
                 "Intelligence": "INT", "Wisdom": "WIS", "Charisma": "CHA"}

MOVEMENT_OPTIONS = [
    ("Move", "Walk up to your Speed.",
     ["You can move up to your Speed. Climbing, swimming and crawling cost "
      "1 extra foot of movement for every foot moved. You can split your "
      "movement before and after other things you do on your turn."]),
    ("Stand up from prone", "Costs half your Speed.",
     ["Standing up from the Prone condition costs an amount of movement equal "
      "to half your Speed. You can't if your Speed is 0."]),
    ("Jump", "Long jump or high jump.",
     ["Long jump: you cover a number of feet up to your Strength score if you "
      "move at least 10 feet in a straight line just before. Without that run "
      "up, you cover half as far.",
      "High jump: you leap up a number of feet equal to 3 + your Strength "
      "modifier (minimum 0) with the same run up, or half as high without it.",
      "Each foot you jump costs 1 foot of movement."]),
]

STANDARD_ACTIONS = [
    ("Dash", "Gain extra movement equal to your Speed.",
     "You gain extra movement for the turn equal to your Speed (after "
     "applying any modifiers). No dice to roll."),
    ("Disengage", "Your movement provokes no Opportunity Attacks.",
     "Your movement doesn't provoke Opportunity Attacks for the rest of the "
     "turn. No dice to roll."),
    ("Dodge", "Attacks against you are harder; Dex saves are easier.",
     "Until the start of your next turn, attack rolls against you have "
     "Disadvantage if you can see the attacker, and you have Advantage on "
     "Dexterity saving throws. You lose this if you have the Incapacitated "
     "condition or your Speed is 0. No dice to roll."),
    ("Help", "Give an ally Advantage.",
     "Help another creature's ability check (it gains Advantage on its next "
     "check for that task), or help an ally attack a creature within 5 feet "
     "of you (the ally has Advantage on its next attack roll against it). "
     "No dice to roll."),
    ("Ready", "Prepare a response to a trigger.",
     "Choose a perceivable trigger and the action you'll take in response. "
     "When the trigger happens, you can use your Reaction to do it. No dice "
     "to roll now."),
]

SKILL_ACTIONS = [
    ("Hide", "Stealth check against DC 15.",
     "Make a Dexterity (Stealth) check. You need to be Heavily Obscured or "
     "behind Three-Quarters or Total Cover. On a result of 15 or higher you "
     "have the Invisible condition until you're discovered.",
     ["Stealth"]),
    ("Influence", "Persuade, deceive, scare or entertain.",
     "Make a Charisma (Deception, Intimidation, Performance or Persuasion) "
     "check, or a Wisdom (Animal Handling) check, to alter a creature's "
     "attitude. The DM sets the DC.",
     ["Deception", "Intimidation", "Performance", "Persuasion",
      "Animal Handling"]),
    ("Search", "Notice something or work something out.",
     "Make a Wisdom (Insight, Medicine, Perception or Survival) check to "
     "find something. The DM sets the DC.",
     ["Insight", "Medicine", "Perception", "Survival"]),
    ("Study", "Recall or investigate lore.",
     "Make an Intelligence (Arcana, History, Investigation, Nature or "
     "Religion) check to recall or learn information. The DM sets the DC.",
     ["Arcana", "History", "Investigation", "Nature", "Religion"]),
]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def plus(dice, mod):
    """'1d6' and 1 -> '1d6 + 1'."""
    if not mod:
        return dice
    return f"{dice} {'+' if mod > 0 else '-'} {abs(mod)}"


def _paragraphs(text):
    return [p for p in re.split(r"\n\n", text) if p.strip()]


def _first_sentence(text, limit=110):
    text = text.strip().split("\n\n")[0]
    cut = text.find(". ")
    if 0 < cut < limit:
        return text[:cut + 1]
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def _mods(record):
    return {k: modifier(v) for k, v in record["ability_scores"].items()}


def _skill_bonuses(sheet):
    return {s["name"]: s["bonus"] for s in sheet["skills"]}


def _make(name, group, summary, intro, detail=None, gate=None, damage=None):
    return {"name": name, "group": group, "summary": summary, "intro": intro,
            "detail": detail or [], "gate": gate, "damage": damage}


def _gate_yes_no(question, yes, no):
    """A gate with only two answers (no 'but I still deal damage')."""
    return {"question": question, "yes": yes, "maybe": None, "no": no}


def _gate(kind, half=False):
    if kind == "save":
        return {"question": "Did the target fail its saving throw?",
                "yes": "Yes, it failed",
                "maybe": ("No, but it still takes half damage" if half
                          else "No, but I still deal damage"),
                "no": "No, it succeeded"}
    if kind == "spell":
        return {"question": "Did your attack hit?", "yes": "Yes",
                "maybe": "No, but I still deal damage", "no": "No"}
    return {"question": "Did you hit?", "yes": "Yes",
            "maybe": "No, but I still deal damage", "no": "No"}


# ---------------------------------------------------------------------------
# weapons
# ---------------------------------------------------------------------------

def owned_weapons(record):
    """{weapon name: how many} found in the starting equipment."""
    text = []
    if isinstance(record.get("inventory"), list):
        parts = [(i["name"], i["qty"]) for i in record["inventory"]
                 if i.get("category") == "Weapons"
                 and i.get("equipped", True)]
    else:
        for key in ("class_equipment", "background_equipment"):
            text.append(str((record.get(key) or {}).get("items", "")))
        parts = []
        for part in re.split(r"[,\n]", ", ".join(text)):
            part = part.strip()
            match = re.match(r"(\d+)\s+(.*)", part)
            parts.append((match.group(2) if match else part,
                          int(match.group(1)) if match else 1))
    found = {}
    for name_part, count in parts:
        for weapon in WEAPONS:
            if re.search(r"(?<![A-Za-z])" + re.escape(weapon) + r"s?(?![A-Za-z])",
                         name_part, re.I):
                found[weapon] = found.get(weapon, 0) + count
    return found


def _proficient(record, weapon):
    category, kind, _, props, _ = WEAPONS[weapon]
    cls = CLASS_DATA.get(record.get("class"), {})
    text = cls.get("weapons", "").lower()
    choices = record.get("class_choices", {})
    order = choices.get("divine_order") or choices.get("primal_order")
    if (record.get("class") == "Cleric" and order == "Protector") or (
            record.get("class") == "Druid" and order == "Warden"):
        text += " martial weapons"
    if category == "Simple":
        return "simple" in text
    if "martial" not in text:
        return False
    tail = text[text.find("martial"):]
    if "that have" in tail:
        return ("light" in tail and "Light" in props) or (
            "finesse" in tail and "Finesse" in props)
    return True


def weapon_options(record, sheet):
    mods = _mods(record)
    prof = sheet["prof"]
    mastery = record.get("class_choices", {}).get("weapon_mastery", [])
    owned = owned_weapons(record)
    extra_attack = any(f.startswith(("Extra Attack", "Two Extra", "Three Extra"))
                       for f in record.get("class_features", []))
    options = []
    for weapon, _count in owned.items():
        category, kind, damage, props, mast = WEAPONS[weapon]
        dice, dtype = damage.split(" ", 1)
        if kind == "Ranged":
            mod = mods["DEX"]
        elif "Finesse" in props:
            mod = max(mods["STR"], mods["DEX"])
        else:
            mod = mods["STR"]
        proficient = _proficient(record, weapon)
        to_hit = mod + (prof if proficient else 0)
        detail = [f"{category} {kind.lower()} weapon. Damage {damage}. "
                  f"Properties: {props}."]
        if not proficient:
            detail.append("You aren't proficient with this weapon, so your "
                          "proficiency bonus isn't added to the attack roll.")
        if weapon in mastery:
            detail.append(f"Weapon Mastery ({mast}): {MASTERY_TEXT.get(mast, '')}")
        if extra_attack:
            detail.append("Extra Attack: when you take the Attack action you "
                          "can attack more than once. Use this option again "
                          "for each attack.")
        options.append(_make(
            f"Attack with {weapon}", "Weapon attacks",
            f"{signed(to_hit)} to hit, {plus(dice, mod)} {dtype}",
            f"Roll a d20 and add {to_hit} ({signed(to_hit)}) to attack with "
            f"your {weapon}.",
            detail, _gate("attack"),
            f"Roll {plus(dice, mod)} {dtype} damage. (On a natural 20, roll "
            "the damage dice twice.)"))
    # Unarmed strike
    if record.get("class") == "Monk":
        row = class_row("Monk", record.get("level", 1))
        die = str(row.get("Martial Arts", "1d6"))
        mod = max(mods["STR"], mods["DEX"])
        unarmed_dmg = f"Roll {plus(die, mod)} Bludgeoning damage."
        summary = f"{signed(mod + prof)} to hit, {plus(die, mod)} Bludgeoning"
        detail = ["Martial Arts: you use Dexterity or Strength for unarmed "
                  "strikes and your Martial Arts die for the damage."]
    else:
        mod = mods["STR"]
        flat = 1 + mod
        unarmed_dmg = f"No roll needed: deal {max(flat, 0)} Bludgeoning damage."
        summary = f"{signed(mod + prof)} to hit, {max(flat, 0)} Bludgeoning"
        detail = ["An Unarmed Strike deals 1 + your Strength modifier "
                  "Bludgeoning damage."]
    options.append(_make(
        "Unarmed Strike", "Weapon attacks", summary,
        f"Roll a d20 and add {mod + prof} ({signed(mod + prof)}) for your "
        "Unarmed Strike.", detail, _gate("attack"), unarmed_dmg))
    return options


def offhand_options(record, sheet):
    """Bonus-action attacks: Two-Weapon Fighting and Martial Arts."""
    mods = _mods(record)
    prof = sheet["prof"]
    out = []
    owned = owned_weapons(record)
    light = {w: c for w, c in owned.items()
             if "Light" in WEAPONS[w][3] and WEAPONS[w][1] == "Melee"}
    if sum(light.values()) >= 2:
        weapon = next(iter(light))
        dice, dtype = WEAPONS[weapon][2].split(" ", 1)
        mod = max(mods["STR"], mods["DEX"]) if "Finesse" in WEAPONS[weapon][3] \
            else mods["STR"]
        to_hit = mod + (prof if _proficient(record, weapon) else 0)
        out.append(_make(
            f"Two-Weapon Fighting ({weapon})", "Weapon attacks",
            f"{signed(to_hit)} to hit, {dice} {dtype} (no ability bonus)",
            f"You took the Attack action with a Light weapon. Roll a d20 and "
            f"add {to_hit} ({signed(to_hit)}) to attack with your other "
            f"Light weapon ({weapon}).",
            ["Extra attack as a Bonus Action with a different Light weapon. "
             "You don't add your ability modifier to its damage (unless the "
             "modifier is negative)."],
            _gate("attack"),
            f"Roll {dice} {dtype} damage. (On a natural 20, roll the damage "
            "dice twice.)"))
    if record.get("class") == "Monk":
        row = class_row("Monk", record.get("level", 1))
        die = str(row.get("Martial Arts", "1d6"))
        mod = max(mods["STR"], mods["DEX"])
        out.append(_make(
            "Martial Arts: Unarmed Strike", "Weapon attacks",
            f"{signed(mod + prof)} to hit, {plus(die, mod)} Bludgeoning",
            f"You took the Attack action with an Unarmed Strike or Monk "
            f"weapon. Roll a d20 and add {mod + prof} ({signed(mod + prof)}).",
            ["Bonus Action Unarmed Strike from your Martial Arts feature."],
            _gate("attack"),
            f"Roll {plus(die, mod)} Bludgeoning damage."))
    return out


# ---------------------------------------------------------------------------
# spells
# ---------------------------------------------------------------------------

def _spell_names(record):
    choices = record.get("class_choices", {})
    magic = record.get("spellcasting") or {}
    species = record.get("species_details", {})
    names = (magic.get("fixed_cantrips", []) + choices.get("cantrips", [])
             + choices.get("prepared_spells", [])
             + record.get("always_prepared_spells", [])
             + species.get("cantrips", []) + species.get("spells", [])
             + list(record.get("feat_spells", {})))
    return list(dict.fromkeys(names))


def _spell_numbers(record, sheet, name):
    """(spell attack bonus, save DC, spellcasting modifier) for this spell."""
    magic = sheet.get("spell")
    mods = _mods(record)
    prof = sheet["prof"]
    ability = magic["ability"] if magic else None
    if name in record.get("feat_spells", {}):
        for feat in record.get("feats", []):
            given = feat.get("choices", {}).get("ability")
            if given in ABILITY_NAMES:
                ability = ABILITY_NAMES[given]
                break
    elif name in (record.get("species_details", {}).get("cantrips", [])
                  + record.get("species_details", {}).get("spells", [])):
        given = record.get("species_choices", {}).get("spell_ability")
        if given in ABILITY_NAMES:
            ability = ABILITY_NAMES[given]
    if not ability:
        ability = "WIS"
    mod = mods[ability]
    return prof + mod, 8 + prof + mod, mod


def spell_option(record, sheet, name, info):
    level = record.get("level", 1)
    kind = info["casting_time"]
    if kind.startswith("Reaction"):
        part = "Reaction"
    elif kind.startswith("Bonus Action"):
        part = "Bonus Action"
    elif kind.startswith("Action"):
        part = "Action"
    else:
        return None, None
    atk, dc, mod = _spell_numbers(record, sheet, name)
    text = " ".join(info["text"])
    main = re.split(r"Using a Higher-Level Spell Slot\.|Cantrip Upgrade\.",
                    text)[0]
    attack = re.search(r"(melee|ranged) spell attack", main, re.I)
    save = re.search(r"(Strength|Dexterity|Constitution|Intelligence|Wisdom|"
                     r"Charisma) saving throw", main)
    heal = re.search(r"regains? (?:a number of )?Hit Points equal to "
                     r"(\d+d\d+)( plus your spellcasting ability modifier)?",
                     main)
    dmg = re.search(r"(\d+d\d+)(?: \+ (\d+))? ([A-Z][a-z]+) damage", main)
    dice = dtype = add = None
    if dmg:
        dice, dtype = dmg.group(1), dmg.group(3)
        add = int(dmg.group(2) or 0)
        if info["level"] == 0 and "damage increases" in text:
            tiers = 1 + (level >= 5) + (level >= 11) + (level >= 17)
            count, sides = dice.split("d")
            dice = f"{int(count) * tiers}d{sides}"
    else:
        alt = re.search(r"([A-Z][a-z]+) damage equal to (\d+d\d+)"
                        r"( plus your spellcasting ability modifier)?", main)
        if alt:
            dtype, dice = alt.group(1), alt.group(2)
            add = mod if alt.group(3) else 0
    slot = ("Cantrip: uses no spell slot." if info["level"] == 0 else
            f"Uses a level {info['level']} spell slot (or a higher one).")
    detail = [f"{info['school']} {'cantrip' if info['level'] == 0 else 'level ' + str(info['level'])}. "
              f"Range {info['range']}. Components {info['components']}. "
              f"Duration {info['duration']}. {slot}"] + list(info["text"])
    label = name
    summary_bits = []
    gate = damage = None
    if attack and dice:
        intro = (f"Roll a d20 and add {atk} ({signed(atk)}) for the spell "
                 f"attack.")
        gate = _gate("attack")
        damage = f"Roll {plus(dice, add)} {dtype} damage."
        summary_bits = [f"{signed(atk)} to hit", f"{plus(dice, add)} {dtype}"]
    elif save and dice:
        stat = save.group(1)
        half = "half as much" in main
        intro = (f"The target makes a DC {dc} {stat} saving throw. Ask for its "
                 f"d20 roll (plus its {stat} save bonus).")
        gate = _gate("spell")
        damage = (f"Roll {plus(dice, add)} {dtype} damage."
                  + (" On a success the target takes half." if half else ""))
        summary_bits = [f"DC {dc} {stat[:3].upper()} save",
                        f"{plus(dice, add)} {dtype}"]
    elif heal:
        amount = plus(heal.group(1), mod if heal.group(2) else 0)
        intro = f"Roll {amount} to see how many Hit Points are restored."
        summary_bits = [f"heals {amount}"]
    elif dice:
        amount = plus(dice, add)
        intro = (f"No attack or save needed. Roll {amount} {dtype} damage "
                 "(see the description for how many times).")
        summary_bits = [f"{amount} {dtype}"]
    elif attack:
        intro = (f"Roll a d20 and add {atk} ({signed(atk)}) for the spell "
                 "attack. See the description for the effect.")
        summary_bits = [f"{signed(atk)} to hit"]
    elif save:
        stat = save.group(1)
        intro = (f"The target makes a DC {dc} {stat} saving throw. See the "
                 "description for what happens.")
        summary_bits = [f"DC {dc} {stat[:3].upper()} save"]
    else:
        intro = "No dice to roll. See the description for the effect."
    summary = ", ".join(summary_bits + [
        "cantrip" if info["level"] == 0 else f"level {info['level']}"])
    if kind != "Action" and kind != "Bonus Action":
        detail.insert(0, f"Casting time: {kind}.")
    option = _make(label, "Spells", summary, intro, detail, gate, damage)
    # what the Spells tab needs: school role, level, and how it grows when
    # cast with a higher-level slot
    upcast = re.search(r"(?:damage|healing) increases by (\d+)d(\d+) for "
                       r"(?:each|every) (?:spell )?slot level above (\d+)",
                       text)
    expr = None
    if heal and heal.group(1):
        dice, add = heal.group(1), (mod if heal.group(2) else 0)
    if dice:
        expr = plus(dice, add or 0)
    option["spell"] = {
        "name": name, "level": info["level"], "role": info.get("role", ""),
        "dice": dice, "add": add or 0, "expr": expr,
        "step": ((int(upcast.group(1)), int(upcast.group(2)))
                 if upcast else None),
        "base_level": int(upcast.group(3)) if upcast else info["level"],
        "scales": "Using a Higher-Level Spell Slot" in text}
    return part, option


# ---------------------------------------------------------------------------
# features
# ---------------------------------------------------------------------------

def _feature_part(text):
    """'Action', 'Bonus Action' or None for a class feature's text."""
    first = text.split("\n\n")[0]
    if re.search(r"Bonus Action", first) and not first.startswith("Reaction"):
        return "Bonus Action"
    if re.search(r"As a Bonus Action", text, re.I):
        return "Bonus Action"
    if re.search(r"Magic action", text):
        return "Action"
    return None


def _known_features(record):
    """[(name, text, level)] class and subclass features up to your level.
    Subclass names look like 'Light Domain: Warding Flare'."""
    cls = CLASS_DATA.get(record.get("class"))
    level = record.get("level", 1)
    if not cls:
        return []
    out = [(f["name"], f["text"], f["level"]) for f in cls["features"]
           if f["level"] <= level]
    sub = (cls["subclasses"].get(record.get("subclass"))
           if record.get("subclass") else None)
    if sub:
        out += [(f"{record['subclass']}: {f['name']}", f["text"], f["level"])
                for f in sub["features"] if f["level"] <= level]
    return out


# ---------------------------------------------------------------------------
# things you can use a limited number of times between rests ("charges")
# ---------------------------------------------------------------------------

# class: [(column in the class table, name, rest rule)]
#   rest rule: "one" = a Short Rest gives 1 back, "all" = a Short Rest gives
#   everything back, None = Long Rest only.  A Long Rest always gives all.
TABLE_POOLS = {
    "Barbarian": [("Rages", "Rage", "one")],
    "Cleric": [("Channel Divinity", "Channel Divinity", "one")],
    "Paladin": [("Channel Divinity", "Channel Divinity", "one")],
    "Druid": [("Wild Shape", "Wild Shape", "one")],
    "Fighter": [("Second Wind", "Second Wind", "one")],
    "Monk": [("Focus Points", "Focus Points", "all")],
    "Sorcerer": [("Sorcery Points", "Sorcery Points", None)],
    "Ranger": [("Favored Enemy", "Favored Enemy", None)],
}

# fixed ones not in a table: (class, from level, name, uses by level, rule)
FIXED_POOLS = [
    ("Fighter", 2, "Action Surge", {2: 1, 17: 2}, "all"),
    ("Fighter", 9, "Indomitable", {9: 1, 13: 2, 17: 3}, None),
    ("Sorcerer", 1, "Innate Sorcery", {1: 2}, None),
    ("Monk", 2, "Uncanny Metabolism", {2: 1}, None),
    ("Cleric", 10, "Divine Intervention", {10: 1}, None),
    ("Warlock", 2, "Magical Cunning", {2: 1}, None),
    ("Wizard", 1, "Arcane Recovery", {1: 1}, None),
]


def _recharge_text(rule):
    if rule == "one":
        return "Short rest: get 1 back. Long rest: get all back."
    if rule == "all":
        return "Short or long rest: get all back."
    return "Long rest: get all back."


def resource_pools(record, sheet):
    """[{key, name, total, rule, recharge, features}] for everything with
    charges that come back on a rest.  'features' are the feature names that
    spend a charge when used."""
    cls = record.get("class")
    level = record.get("level", 1)
    mods = _mods(record)
    known = _known_features(record)
    pools = {}

    def add(name, total, rule, features=()):
        if total and total > 0 and name not in pools:
            pools[name] = {"key": name, "name": name, "total": int(total),
                           "rule": rule, "recharge": _recharge_text(rule),
                           "features": set(features) | {name}}

    row = (CLASS_DATA.get(cls, {}).get("table") or [{}] * 20)[level - 1]
    for column, name, rule in TABLE_POOLS.get(cls, []):
        add(name, row.get(column, 0), rule)
    for fcls, start, name, steps, rule in FIXED_POOLS:
        if fcls == cls and level >= start:
            add(name, [n for lv, n in sorted(steps.items()) if lv <= level][-1],
                rule)
    if cls == "Bard":
        add("Bardic Inspiration", max(1, mods["CHA"]),
            "all" if level >= 5 else None)
    for name, text, _ in known:
        base = name.split(": ")[-1]
        if base in pools:
            continue
        per_mod = re.search(r"number of times equal to your (\w+) modifier "
                            r"\(minimum of once\)", text)
        once = re.search(r"can.t (?:use it|use this feature|do so|take this "
                         r"action|cast it in this way)[^.]*again until you "
                         r"finish a (?:Short or )?Long Rest", text)
        if per_mod and per_mod.group(1) in ABILITY_NAMES:
            total = max(1, mods[ABILITY_NAMES[per_mod.group(1)]])
        elif once:
            total = 1
        else:
            continue
        short = bool(re.search(r"regain all expended uses[^.]*Short or Long "
                               r"Rest|can.t[^.]*again until you finish a "
                               r"Short or Long Rest", text))
        add(base, total, "all" if short else None)
    for name, text, _ in known:       # "Improved Warding Flare" and the like
        base = name.split(": ")[-1]
        if base.startswith("Improved ") and base[9:] in pools:
            pools[base[9:]]["rule"] = "all"
            pools[base[9:]]["recharge"] = _recharge_text("all")
    from class_combat import extra_pools
    for name, total, rule in extra_pools(record, sheet):
        add(name, total, rule)
    return list(pools.values())


def _pool_for(name, text, pools):
    """The pool a feature spends from, or None."""
    base = name.split(": ")[-1]
    for pool in pools:
        if base in pool["features"]:
            return pool
    for pool in pools:
        if re.search(r"expend (?:a|one) use of (?:your |this class.s )?"
                     + re.escape(pool["name"]), text):
            return pool
    return None


def _spend_note(pool):
    return f" Uses 1 {pool['name']} charge." if pool else ""


def cleric_channel_options(record, sheet, pool):
    """Channel Divinity for a Cleric, one card per effect, written for a new
    player: what to do, what to roll, what happens."""
    level = record.get("level", 1)
    wis = _mods(record)["WIS"]
    dc = sheet["spell"]["dc"] if sheet.get("spell") else 8 + sheet["prof"] + wis
    spark_dice = f"{1 + (level >= 7) + (level >= 13) + (level >= 18)}d8"
    spark = plus(spark_dice, wis)
    cost = "Costs 1 Channel Divinity charge."
    out = []

    def add(name, summary, intro, detail, gate=None, damage=None, role=None):
        option = _make(name, "Class features", f"{summary} {cost}", intro,
                       detail, gate, damage)
        option["pool"] = pool["key"] if pool else None
        option["role"] = role      # Defence / Utility: colour and symbol
        out.append(("Action", option))

    spark_rules = _first_paragraph_starting(record, "Channel Divinity",
                                            "Divine Spark.")
    add("Divine Spark: Heal",
        f"Heal a creature within 30 ft. for {spark}.",
        "Heal one creature:\n"
        "1. Choose a creature you can see within 30 feet (not yourself).\n"
        f"2. Roll {spark} (a d8 per die, plus your Wisdom modifier).\n"
        "3. That creature regains that many Hit Points.",
        spark_rules, role="Defence")
    add("Divine Spark: Damage",
        f"A creature within 30 ft. makes a DC {dc} CON save or takes "
        f"{spark} damage.",
        "Harm one creature:\n"
        "1. Choose a creature you can see within 30 feet.\n"
        f"2. It makes a DC {dc} Constitution saving throw. Ask for its d20 "
        "roll (plus its Constitution save bonus).",
        spark_rules, _gate("save", True),
        f"Roll {spark}. You choose whether it is Necrotic or Radiant damage.\n"
        "A creature that failed its save takes the full amount. A creature "
        "that succeeded takes half (round down).")
    turn_rules = _first_paragraph_starting(record, "Channel Divinity",
                                           "Turn Undead.")
    turn_intro = ("Censure the Undead:\n"
                  "1. Hold up your Holy Symbol.\n"
                  "2. Each Undead of your choice within 30 feet makes a "
                  f"DC {dc} Wisdom saving throw. Ask for each one's d20 roll "
                  "(plus its Wisdom save bonus).")
    turn_gate = _gate_yes_no("Did any Undead fail the saving throw?",
                             "Yes, at least one failed",
                             "No, they all succeeded")
    turn_effect = ("Each Undead that failed is Frightened and Incapacitated "
                   "for 1 minute. It tries to move as far from you as it can "
                   "on its turns.\nThe effect ends early on a creature if it "
                   "takes any damage, if you are Incapacitated, or if you "
                   "die.")
    add("Turn Undead",
        f"Undead within 30 ft. make a DC {dc} WIS save or are Frightened "
        "and Incapacitated.", turn_intro, turn_rules, turn_gate, turn_effect,
        role="Utility")
    if level >= 5:
        sear = f"{max(1, wis)}d8"
        sear_rules = _first_paragraph_starting(record, "Sear Undead",
                                               "Whenever you use Turn Undead")
        add("Turn Undead + Sear Undead",
            f"Turn Undead, and Undead that fail also take {sear} Radiant "
            "damage.", turn_intro, turn_rules + sear_rules, turn_gate,
            turn_effect + "\n\nSear Undead: roll " + sear + " (one d8 for "
            "each point of your Wisdom modifier, minimum 1) and add them up. "
            "Each Undead that failed takes that much Radiant damage. This "
            "damage does not end the turn effect.", role="Utility")
    if record.get("subclass") == "Light Domain" and level >= 3:
        burst = plus("2d10", level)
        rad = _first_paragraph_starting(record, "Light Domain: Radiance of "
                                        "the Dawn", "As a Magic action")
        add("Radiance of the Dawn",
            f"30 ft. burst of light: DC {dc} CON save or {burst} Radiant "
            "damage.",
            "Flash of light:\n"
            "1. Hold up your Holy Symbol. Light bursts out 30 feet in every "
            "direction from you. Magical Darkness in that area is "
            "dispelled.\n"
            "2. Pick which creatures in the area are affected (you can leave "
            "your friends out).\n"
            f"3. Each one makes a DC {dc} Constitution saving throw. Ask for "
            "each d20 roll (plus the Constitution save bonus).",
            rad, _gate("save", True),
            f"Roll {burst} Radiant damage (2d10 plus your Cleric level). "
            "Roll it once and use that number for everyone.\n"
            "A creature that failed takes the full amount. A creature that "
            "succeeded takes half.")
    return out


def _first_paragraph_starting(record, feature, start):
    """[paragraph] of a feature's text that begins with `start` (for the
    Details button)."""
    for name, text, _ in _known_features(record):
        if name == feature:
            return [p for p in _paragraphs(text) if p.startswith(start)]
    return []


OPPORTUNITY_INTRO = ("1. A creature you can see moves out of your reach "
                      "(without Disengaging).\n"
                      "2. Use your Reaction to make one melee attack against "
                      "it, before it leaves.\n")


def opportunity_attacks(action_options):
    """One Opportunity Attack card per melee weapon (and Unarmed Strike)."""
    out = []
    for o in action_options:
        if o["group"] != "Weapon attacks" or o["name"].startswith("Two-"):
            continue
        weapon = o["name"].replace("Attack with ", "")
        if weapon != "Unarmed Strike" and WEAPONS.get(weapon, ("", ""))[1] \
                != "Melee":
            continue
        new = dict(o)
        new["name"] = f"Opportunity Attack ({weapon})"
        new["group"] = "Reactions"
        new["summary"] = o["summary"] + ". Uses your Reaction."
        new["intro"] = OPPORTUNITY_INTRO + "3. " + o["intro"]
        new["detail"] = ["Opportunity Attack: when a creature you can see "
                         "leaves your reach, you can take a Reaction to make "
                         "one melee attack against it with a weapon or an "
                         "Unarmed Strike. The attack happens just before it "
                         "leaves your reach."] + o["detail"]
        out.append(new)
    return out


# colour/symbol for class features that aren't damage (Defence or Utility)
FEATURE_ROLES = {"Warding Flare": "Defence"}


def class_feature_options(record, sheet=None, pools=None, spells=None):
    out = []
    pools = pools or []
    skip = {"Spellcasting", "Pact Magic", "Extra Attack", "Weapon Mastery",
            "Ability Score Improvement"}
    if sheet:
        from class_combat import class_specific
        cards, handled = class_specific(record, sheet, pools, spells or {})
        out += cards
        skip |= handled
    if record.get("class") == "Cleric" and sheet:
        skip |= {"Channel Divinity", "Light Domain: Radiance of the Dawn"}
        if record.get("level", 1) >= 2:
            pool = next((p for p in pools if p["name"] == "Channel Divinity"),
                        None)
            out += cleric_channel_options(record, sheet, pool)
    for name, text, _ in _known_features(record):
        if name in skip or name.split(": ")[-1] in skip:
            continue
        part = _feature_part(text)
        if not part and re.search(r"\bReaction\b", text.split("\n\n")[0]):
            part = "Reaction"
        if part:
            pool = _pool_for(name, text, pools)
            how = ("This uses your Reaction. " if part == "Reaction" else "") + ("Follow the description below and roll any dice it asks "
                   "for." + (f" This uses 1 {pool['name']} charge."
                             if pool else ""))
            option = _make(f"Use {name}", "Class features",
                           _first_sentence(text) + _spend_note(pool), how,
                           _paragraphs(text))
            option["pool"] = pool["key"] if pool else None
            option["role"] = FEATURE_ROLES.get(name.split(": ")[-1])
            if part == "Reaction":
                option["group"] = "Reactions"
            out.append((part, option))
    return out


def species_options(record, sheet, species_data):
    info = species_data.get(record.get("species"), {})
    have = set(record.get("species_details", {}).get("traits", []))
    level = record.get("level", 1)
    mods = _mods(record)
    out = []
    for trait in info.get("traits", []):
        if trait["name"] not in have:
            continue
        text = " ".join(trait["text"])
        if trait["name"] == "Breath Weapon":
            ancestry = record.get("species_choices", {}).get("ancestry")
            dtype = next((o.get("damage_type") for c in info.get("choices", [])
                          if c.get("key") == "ancestry"
                          for o in c.get("options", [])
                          if o["name"] == ancestry), "")
            tiers = 1 + (level >= 5) + (level >= 11) + (level >= 17)
            dc = 8 + mods["CON"] + sheet["prof"]
            dice = f"{tiers}d10"
            out.append(("Action", _make(
                "Breath Weapon", "Species traits",
                f"DC {dc} DEX save, {dice} {dtype}".replace("  ", " "),
                f"Use this in place of one of your attacks. Each creature in "
                f"the 15-foot Cone or 30-foot Line makes a DC {dc} Dexterity "
                "saving throw. Ask for their d20 rolls.",
                [text], _gate("save", True),
                f"Roll {dice} {dtype} damage. Creatures that succeeded take "
                "half.")))
            continue
        part = _feature_part(text)
        if part:
            out.append((part, _make(
                f"Use {trait['name']}", "Species traits",
                _first_sentence(text),
                "Follow the description below and roll any dice it asks for.",
                [text])))
    return out


# ---------------------------------------------------------------------------
# everything
# ---------------------------------------------------------------------------

def combat_options(record, sheet, spells, species_data):
    """{"Movement": [...], "Action": [...], "Bonus Action": [...]}."""
    bonuses = _skill_bonuses(sheet)
    speed = sheet["speed"]
    out = {part: [] for part in TURN_PARTS + ["Reaction"]}

    for name, summary, detail in MOVEMENT_OPTIONS:
        intro = (f"Your Speed is {speed} feet. No dice to roll." if
                 name == "Move" else "No dice to roll.")
        if name == "Jump":
            strength = record["ability_scores"]["STR"]
            intro = (f"Long jump up to {strength} ft. with a 10 ft. run up "
                     f"({strength // 2} ft. standing). High jump "
                     f"{max(0, 3 + modifier(strength))} ft. with a run up. "
                     "No dice to roll.")
        out["Movement"].append(_make(name, "Movement", summary, intro, detail))

    out["Action"] += weapon_options(record, sheet)
    spell_options = []
    for name in _spell_names(record):
        info = spells.get(name)
        if not info:
            continue
        part, option = spell_option(record, sheet, name, info)
        if option:
            spell_options.append((part, option))
    for part, option in spell_options:
        if part == "Reaction":
            option["group"] = "Reactions"
        out[part].append(option)
    for part, option in class_feature_options(
            record, sheet, resource_pools(record, sheet), spells):
        out[part].append(option)
    for part, option in species_options(record, sheet, species_data):
        out[part].append(option)
    for name, summary, text in STANDARD_ACTIONS:
        out["Action"].append(_make(name, "Standard actions", summary, text,
                                   [text]))
    for name, summary, text, skills in SKILL_ACTIONS:
        lines = ", ".join(f"{s} {signed(bonuses[s])}" for s in skills)
        out["Action"].append(_make(
            name, "Standard actions", summary,
            f"Roll a d20 and add your skill bonus: {lines}.", [text]))
    out["Bonus Action"] += offhand_options(record, sheet)
    out["Reaction"] += opportunity_attacks(out["Action"])
    return out


# ---------------------------------------------------------------------------
# tabs, spell slots and casting at a higher level
# ---------------------------------------------------------------------------

TAB_OF_GROUP = {"Weapon attacks": "Attacks", "Spells": "Spells",
                "Class features": "Character abilities",
                "Reactions": "Reactions",
                "Species traits": "Character abilities",
                "Standard actions": "Other actions", "Movement": "Movement"}
TAB_ORDER = ["Attacks", "Spells", "Character abilities", "Reactions",
             "Other actions",
             "Movement"]


def tabs_for(options):
    """The tab names that have something in them, in a sensible order."""
    have = {TAB_OF_GROUP.get(o["group"], o["group"]) for o in options}
    return [t for t in TAB_ORDER if t in have]


def slot_table(record):
    """[(spell level, total slots, slots used)] for the character."""
    slots = (record.get("spellcasting") or {}).get("slots", {})
    used = record.get("slots_used", {})
    return [(int(level), total, min(int(used.get(level, 0)), total))
            for level, total in sorted(slots.items(), key=lambda kv: int(kv[0]))
            if total]


def castable_levels(option, record):
    """Slot levels this spell can be cast at (that still have a slot left)."""
    info = option.get("spell") or {}
    base = info.get("level", 0)
    if not base:
        return []
    return [level for level, total, used in slot_table(record)
            if level >= base and used < total]


def cast_variant(option, slot_level):
    """The option as it reads when cast with a slot of this level."""
    new = dict(option)
    info = option.get("spell") or {}
    base = info.get("base_level", info.get("level", 0))
    if slot_level is None or not info.get("level"):
        return new
    note = f"(Cast with a level {slot_level} slot.) "
    extra = slot_level - base
    old = info.get("expr")
    if old and info.get("step") and extra > 0:
        n, sides = info["step"]
        count, base_sides = info["dice"].split("d")
        if int(base_sides) == sides:
            dice = f"{int(count) + n * extra}d{sides}"
        else:
            dice = f"{info['dice']} + {n * extra}d{sides}"
        fresh = plus(dice, info["add"])
        for key in ("intro", "damage", "summary"):
            if new.get(key):
                new[key] = new[key].replace(old, fresh)
    elif extra > 0 and info.get("scales"):
        new["intro"] = new["intro"] + (" Check the description for what "
                                       "changes at higher levels.")
    new["intro"] = note + new["intro"]
    return new


def pool_table(record, sheet):
    """[(pool, used)] with `used` read from the saved file."""
    used = record.get("uses_used", {})
    return [(p, min(int(used.get(p["key"], 0)), p["total"]))
            for p in resource_pools(record, sheet)]


def rest(record, sheet, kind):
    """Apply a Short or Long Rest to spell slots and charges (in place)."""
    used = record.setdefault("uses_used", {})
    if kind == "long":
        record["slots_used"] = {}
        record["uses_used"] = {}
        return
    if record.get("class") == "Warlock":     # Pact Magic slots come back
        record["slots_used"] = {}
    for pool in resource_pools(record, sheet):
        if pool["rule"] == "all":
            used.pop(pool["key"], None)
        elif pool["rule"] == "one" and used.get(pool["key"], 0) > 0:
            used[pool["key"]] -= 1


# ---------------------------------------------------------------------------
# damage types: a symbol and a colour for each
# ---------------------------------------------------------------------------

DAMAGE_TYPES = {
    "Bludgeoning": ("🔨", "#9E9E9E"), "Piercing": ("🏹", "#9E9E9E"),
    "Slashing": ("🗡️", "#9E9E9E"),
    "Acid": ("☣️", "#AEEA00"), "Cold": ("❄️", "#ECEFF1"),
    "Fire": ("🔥", "#E53935"), "Force": ("🌬️", "#1E88E5"),
    "Lightning": ("⚡", "#FDD835"), "Necrotic": ("💀", "#1ABC9C"),
    "Poison": ("☠️", "#43A047"), "Psychic": ("🧠", "#8E24AA"),
    "Radiant": ("⭐", "#FFB300"), "Thunder": ("🌩️", "#3949AB"),
}


def damage_types(option):
    """Damage types an option deals, in the order they're mentioned (looks at
    the summary and the damage line, not the long rules text)."""
    text = f"{option.get('summary', '')} {option.get('damage') or ''}"
    found = []
    for match in re.finditer(r"\b(" + "|".join(DAMAGE_TYPES) + r")\b", text):
        if match.group(1) not in found:
            found.append(match.group(1))
    return found


def tint(color, amount=0.22, base=(30, 30, 30)):
    """A dark version of `color` (blended into the card background)."""
    rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    mixed = [round(b + (c - b) * amount) for c, b in zip(rgb, base)]
    return "#%02X%02X%02X" % tuple(mixed)


# Utility and Defence spells (shown when the spell deals no damage type)
ROLE_STYLE = {"Defence": ("🛡️", "#EC407A"), "Utility": ("🧰", "#FB8C00")}