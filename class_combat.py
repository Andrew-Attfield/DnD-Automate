"""
Class-specific combat options (no user-interface code).

`class_specific(record, sheet, pools, spells)` returns
    (cards, skip)
where `cards` is a list of (turn part, option) and `skip` is a set of class
feature names that now have proper cards (so the generic "Use ..." card is
left out).  `extra_pools(record, sheet)` adds charge pools that the class
table does not list.  `rider_lines(...)` returns the extra damage / rules
reminders to show next to an attack.

Extra option keys used by the screens (all optional):
    pool          the charge pool the card spends from
    cost          how many charges it spends (default 1)
    points        True: ask how many points to spend (Lay On Hands)
    free          True: uses no part of the turn (no action required)
    adds_effect   {"name", "kind", "entry"} effect added when used
    replaces      effect-name prefix removed when the effect is added
    removes_effect effect-name prefix removed when used
    requires_effect effect-name prefix that must be active to show the card
    form          name of the form this card switches you into (it becomes
                  your Current form from your next turn)
    requires_form form-name prefix: card only shows while in that form
    gain_pool     pool key that gets one charge back

CHECK AGAINST YOUR HANDBOOK: rules wording below is written from the class
data and memory; the numbers are worked out from your level and scores.
"""

import math
import re

from combat import (DAMAGE_TYPES, _make, _gate, _gate_yes_no, _mods, _paragraphs,
                    _known_features, plus, signed, spell_option)
from class_engine import CLASS_DATA, class_row

try:                                   # beast stat blocks (optional)
    import json
    import os
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "beasts.json"), encoding="utf-8") as _f:
        BEASTS = json.load(_f)
except Exception:                      # pragma: no cover
    BEASTS = {}


TRICKERY = ("👥", "#00ACC1")
CORONA = ("☀️", "#FFCA28")
MAJESTY = ("👑", "#F9A825")     # symbol and colour of the Glamour forms


def _level(record):
    return record.get("level", 1)


def _choice(record, key):
    return record.get("class_choices", {}).get(key)


def _effect_names(record):
    return [e["name"] for e in record.get("effects", [])]


def active_form(record):
    """Name of the form you're in (None = default form).  A form you just
    took on only counts from your next turn."""
    form = record.get("form")
    if form and not form.get("pending"):
        return form["name"]
    return None


def _has_effect(record, prefix):
    return any(n.startswith(prefix) for n in _effect_names(record))


def _pool(pools, name):
    return next((p for p in pools if p["name"] == name), None)


def _feature_text(record, name):
    for fname, text, _ in _known_features(record):
        if fname.split(": ")[-1] == name:
            return text
    return ""


def _has_feature(record, name):
    return any(f.split(": ")[-1] == name
               for f, _t, _l in _known_features(record))


def _card(name, summary, intro, detail=None, gate=None, damage=None,
          group="Class features", **extra):
    option = _make(name, group, summary, intro, detail or [], gate, damage)
    option.setdefault("pool", None)
    option["role"] = extra.pop("role", None)
    option.update(extra)
    return option


def _effect(name, kind="buff", **entry):
    return {"name": name, "kind": kind, "entry": entry}


# ---------------------------------------------------------------------------
# extra pools
# ---------------------------------------------------------------------------

def extra_pools(record, sheet):
    """[(name, total, rule)] pools missing from the class tables."""
    cls, level = record.get("class"), _level(record)
    mods = _mods(record)
    out = []
    if cls == "Paladin":
        out.append(("Lay On Hands", 5 * level, None))
    if cls == "Fighter" and record.get("subclass") == "Battle Master":
        count = 4 + (level >= 7) + (level >= 15)
        out.append(("Superiority Dice", count, "all"))
    if cls == "Rogue" and record.get("subclass") == "Soulknife" and level >= 3:
        out.append(("Psionic Energy Dice",
                    (4 if level < 5 else 6 if level < 9 else 8 if level < 13
                     else 10 if level < 17 else 12), "one"))
    if cls == "Barbarian" and record.get("subclass") == "Path of the Zealot":
        if level >= 3:
            out.append(("Warrior of the Gods",
                        4 + (level >= 6) + (level >= 12) + (level >= 17),
                        None))
    if cls == "Warlock" and record.get("subclass") == "Celestial Patron":
        out.append(("Healing Light", 1 + level, None))
    if cls == "Wizard" and record.get("subclass") == "Diviner":
        out.append(("Portent", 2 + (level >= 14), None))
    if cls == "Wizard" and record.get("subclass") == "Abjurer":
        out.append(("Arcane Ward", 2 * level + mods["INT"], None))
    return out


POINT_POOLS = ("Lay On Hands", "Healing Light", "Warrior of the Gods")


def superiority_die(level):
    return "d12" if level >= 18 else "d10" if level >= 10 else "d8"


def bardic_die(level):
    return ("d12" if level >= 15 else "d10" if level >= 10
            else "d8" if level >= 5 else "d6")


# ---------------------------------------------------------------------------
# Druid
# ---------------------------------------------------------------------------

_SAVE_WORDS = ("Strength", "Dexterity", "Constitution", "Intelligence",
               "Wisdom", "Charisma")


def _clean_dash(text):
    return text.replace("\u2212", "-")


def beast_actions(name):
    """Everything a beast form can do, from its stat block.  Each entry:
    {"part": "Action"/"Bonus Action"/"Reaction", "name", "text", "kind":
    "attack"/"save"/"other", plus to_hit, dice, dtype, rest (attacks) or
    save, dc, dice, dtype, half (saves)}."""
    block = BEASTS.get(name) or {}
    sections = block.get("sections", {})
    out = []
    for section, part in (("Actions", "Action"),
                          ("Bonus Actions", "Bonus Action"),
                          ("Reactions", "Reaction")):
        for line in sections.get(section, []):
            m = re.match(r"([^.]+?)\. (.*)", line, re.S)
            if not m:
                continue
            title, body = m.group(1), m.group(2)
            entry = {"part": part, "name": re.sub(r" \([^)]*\)$", "", title),
                     "title": title, "text": line, "kind": "other"}
            atk = re.match(r"(Melee or Ranged|Melee|Ranged) Attack Roll: "
                           r"([+\-\u2212]\d+)(.*?)Hit: (\d+)(?: \(([^)]+)\))? "
                           r"(\w+) damage\.?(.*)", body, re.S)
            save = re.match(r"(%s) Saving Throw: DC (\d+)(.*)"
                            % "|".join(_SAVE_WORDS), body, re.S)
            if atk:
                entry.update(kind="attack", melee=atk.group(1),
                             to_hit=_clean_dash(atk.group(2)),
                             dice=atk.group(5) or atk.group(4),
                             dtype=atk.group(6), rest=atk.group(7).strip(),
                             reach=atk.group(3).strip(" ,"))
            elif save:
                rest = save.group(3)
                dmg = re.search(r"(\d+) \(([^)]+)\) (\w+) damage", rest)
                entry.update(kind="save", save=save.group(1),
                             dc=save.group(2),
                             dice=dmg.group(2) if dmg else None,
                             dtype=dmg.group(3) if dmg else None,
                             half="Success: Half damage" in rest,
                             rest=rest.strip(" ,"))
            out.append(entry)
    return out


def _beast_attacks(name):
    """[(attack name, text, to_hit, dice, damage type, rest)] for a beast."""
    return [(e["name"], e["melee"], e["to_hit"], e["dice"], e["dtype"],
             e["rest"]) for e in beast_actions(name) if e["kind"] == "attack"]


def beast_stat_lines(name, ac=None):
    """The whole stat block as plain lines (for the details panel)."""
    block = BEASTS.get(name) or {}
    if not block:
        return []
    lines = [f"{block.get('size', '')} {block.get('type', '')}".strip(),
             f"AC {ac or block.get('ac')}    Initiative "
             f"{block.get('initiative')}    HP {block.get('hp')}",
             f"Speed {block.get('speed')}"]
    abil = block.get("abilities", {})
    if abil:
        lines.append("    ".join(f"{a} {v['score']} ({v['mod']})"
                                 for a, v in abil.items()))
        lines.append("Saving throws: " + "    ".join(
            f"{a} {v['save']}" for a, v in abil.items()))
    for label, value in block.get("fields", {}).items():
        lines.append(f"{label}: {value}")
    lines.append(f"Challenge Rating: {block.get('cr')}")
    for section in ("Traits", "Actions", "Bonus Actions", "Reactions"):
        entries = block.get("sections", {}).get(section, [])
        if entries:
            lines.append(section.upper())
            lines += entries
    return lines


def beast_traits(name):
    """[(trait name, text)] - the passive parts of a stat block."""
    out = []
    for line in (BEASTS.get(name) or {}).get("sections", {}).get(
            "Traits", []):
        m = re.match(r"([^.]+)\. (.*)", line, re.S)
        out.append((m.group(1), line) if m else (line, line))
    return out


def beast_form_summary(name, temp_hp=None, ac=None):
    """One-line summary for the Current form box."""
    block = BEASTS.get(name) or {}
    if not block:
        return ""
    text = f"AC {ac or block.get('ac')}, Speed {block.get('speed')}"
    if temp_hp:
        text += f", {temp_hp} temporary HP"
    return text


def _wild_shape_cards(record, sheet, pools, out, skip):
    level = _level(record)
    pool = _pool(pools, "Wild Shape")
    if not pool:
        return
    skip.add("Wild Shape")
    forms = [f for f in (_choice(record, "known_forms") or []) if f in BEASTS]
    moon = record.get("subclass") == "Circle of the Moon"
    mods = _mods(record)
    for form in forms:
        block = BEASTS[form]
        ac = block.get("ac", "?")
        if moon:
            try:
                ac = str(max(int(str(ac).split()[0]), 13 + mods["WIS"]))
            except ValueError:
                pass
        temp = 3 * level if moon else level
        summary = (f"AC {ac}, speed {block.get('speed', '?')}, "
                   f"{temp} temporary HP. Uses 1 Wild Shape charge.")
        intro = (f"Become a {form}. Gain {temp} Temporary Hit Points. "
                 "Use the beast's Armor Class, speed and attacks; you keep "
                 "your own mental scores, skills and saving throws. If the "
                 "temporary hit points run out, you stay in the form.")
        detail = beast_stat_lines(form, ac)
        if moon:
            detail.append("Circle Forms: your AC is 13 + your Wisdom "
                          "modifier if that's better than the beast's, and "
                          "you gain 3 times your Druid level in temporary "
                          "hit points.")
        out.append(("Bonus Action", _card(
            f"Wild Shape: {form}", summary, intro, detail,
            pool=pool["key"], form=f"Wild Shape: {form}", role="Utility",
            beast=True,
            adds_effect=_effect(
                f"Wild Shape: {form}", "buff",
                notes=[f"You are {'an' if form[0] in 'AEIOU' else 'a'} "
                       f"{form}: AC {ac}, Speed "
                       f"{str(block.get('speed')).rstrip('.')}. "
                       f"Temp HP {temp}.",
                       "Use the beast's actions in the combat lists. Spells "
                       "can't be cast in beast form."]
                      + [f"Trait: {t}" for _n, t in beast_traits(form)],
                desc=f"You are in {form} form. You use its Armor Class, "
                     "Speed and attacks, and keep your mind. Leave the form "
                     "early as a Bonus Action."))))
        for act in beast_actions(form):
            who = f"{form}: {act['name']}"
            gate_form = f"Wild Shape: {form}"
            if act["kind"] == "attack":
                dtype = act["dtype"]
                if moon and level >= 6:     # Improved Circle Forms
                    dtype += " or Radiant"
                out.append((act["part"], _card(
                    who, f"{act['to_hit']} to hit, {act['dice']} {dtype}",
                    f"Roll a d20 and add {act['to_hit'].lstrip('+')} for "
                    f"the {form}'s {act['name']}.",
                    [f"{act['melee']} attack. {act['rest']}".strip(),
                     act["text"]],
                    _gate("attack"),
                    f"Roll {act['dice']} {dtype} damage. (On a natural 20, "
                    "roll the damage dice twice.)"
                    + (f" {act['rest']}" if act["rest"] else ""),
                    group="Weapon attacks", requires_form=gate_form,
                    beast=True)))
            elif act["kind"] == "save":
                has_dmg = bool(act["dice"])
                out.append((act["part"], _card(
                    who, f"DC {act['dc']} {act['save'][:3].upper()} save"
                    + (f", {act['dice']} {act['dtype']}" if has_dmg else ""),
                    act["text"], [act["text"]],
                    _gate("save", act["half"]) if has_dmg else None,
                    (f"Roll {act['dice']} {act['dtype']} damage."
                     + (" Half damage if it succeeds." if act["half"]
                        else "")) if has_dmg else None,
                    group="Reactions" if act["part"] == "Reaction"
                    else "Class features", requires_form=gate_form,
                    beast=True, role="Utility")))
            else:
                out.append((act["part"], _card(
                    who, act["text"].split(". ", 1)[-1][:110], act["text"],
                    [act["text"]],
                    group=("Reactions" if act["part"] == "Reaction"
                           else "Weapon attacks"
                           if act["name"] == "Multiattack"
                           else "Class features"),
                    requires_form=gate_form, beast=True, role="Utility")))
    if moon and level >= 10 and _pool(pools, "Moonlight Step"):
        skip.add("Circle of the Moon: Moonlight Step")
        mp = _pool(pools, "Moonlight Step")
        out.append(("Bonus Action", _card(
            "Moonlight Step", "Teleport 30 ft. and Advantage on your next "
            "attack this turn.", "Teleport up to 30 feet to a space you can "
            "see. You have Advantage on the next attack roll you make this "
            "turn." + (" You can also teleport one willing creature within "
                       "10 ft." if level >= 14 else ""),
            _paragraphs(_feature_text(record, "Moonlight Step")),
            pool=mp["key"], role="Utility")))
    if moon:
        skip |= {"Circle of the Moon: Circle Forms",
                 "Circle of the Moon: Improved Circle Forms",
                 "Circle of the Moon: Lunar Form"}
    if level >= 5 and _has_feature(record, "Wild Resurgence"):
        skip.add("Wild Resurgence")
        out.append(("Bonus Action", _card(
            "Wild Resurgence: get a Wild Shape charge", "Spend a spell slot.",
            "Once per turn, if you have no Wild Shape uses left, give "
            "yourself one by spending a spell slot. Tick off one spell slot "
            "on the slot tracker yourself. No action needed.",
            _paragraphs(_feature_text(record, "Wild Resurgence")),
            free=True, gain_pool=pool["key"], role="Utility")))


def _starry_cards(record, sheet, pools, spells, out, skip):
    if record.get("subclass") != "Circle of the Stars" or _level(record) < 3:
        return
    level = _level(record)
    wis = _mods(record)["WIS"]
    pool = _pool(pools, "Wild Shape")
    dice = "2d8" if level >= 10 else "1d8"
    skip |= {"Circle of the Stars: Starry Form",
             "Circle of the Stars: Twinkling Constellations"}
    text = _feature_text(record, "Starry Form")
    paras = _paragraphs(text)
    resist = ["Bludgeoning", "Piercing", "Slashing"] if level >= 14 else []
    base_notes = ["Your starry form sheds Bright Light 10 ft. and Dim Light "
                  "another 10 ft. It lasts 10 minutes."]
    if resist:
        base_notes.append("Full of Stars: you resist Bludgeoning, Piercing "
                          "and Slashing damage.")
    arrow = plus(dice, wis)
    atk = sheet["spell"]["attack"] if sheet.get("spell") else sheet["prof"] + wis
    forms = {
        "Archer": (f"Spell attack {signed(atk)}, {arrow} Radiant. As a "
                   "Bonus Action each turn while it lasts, fire an arrow "
                   "(Starry Archer: Arrow).",
                   [f"On a hit, the arrow deals {arrow} Radiant damage."]),
        "Chalice": (f"Healing spells with a slot also heal {arrow} to you or "
                    "a creature within 30 ft.",
                    [f"When you cast a healing spell with a slot, you or "
                     f"another creature within 30 ft. regains {arrow} HP."]),
        "Dragon": ("Minimum 10 on Intelligence and Wisdom checks and "
                   "Constitution saves to keep concentration."
                   + (" Fly Speed 20 ft. and hover." if level >= 10 else ""),
                   ["When you make an Intelligence or Wisdom check or a "
                    "Constitution saving throw to maintain concentration, "
                    "treat a d20 roll of 9 or lower as a 10."
                    + (" You also have a Fly Speed of 20 feet and can hover."
                       if level >= 10 else "")]),
    }
    for form, (summary, notes) in forms.items():
        name = f"Starry Form: {form}"
        entry = dict(notes=base_notes + notes, resist=resist)
        card = _card(
            name, summary + (" Uses 1 Wild Shape charge." if pool else ""),
            f"Your body glows with the {form} constellation. Spend a Wild "
            "Shape charge. It lasts 10 minutes, or until you dismiss it, "
            "are Incapacitated, or use the feature again.",
            paras, pool=pool["key"] if pool else None,
            form=name, starry=True, role=(None if form == "Archer" else
                             "Defence" if form == "Chalice" else "Utility"),
            adds_effect=_effect(
                name, "buff",
                desc=f"Starry Form ({form}): " + " ".join(notes),
                **entry))
        if form == "Archer":
            card.update(gate=_gate("spell"),
                        damage=f"Roll {arrow} Radiant damage.",
                        intro=f"Your Archer constellation glows, and you "
                              f"fire the first arrow: roll a d20 and add "
                              f"{atk} ({signed(atk)}) for a ranged spell "
                              "attack at a target within 60 feet.")
        else:
            card["gate"], card["damage"] = None, None
        out.append(("Bonus Action", card))
    out.append(("Bonus Action", _card(
        "Starry Archer: Arrow", f"{signed(atk)} to hit, {arrow} Radiant",
        f"Roll a d20 and add {atk} ({signed(atk)}) for a ranged spell attack "
        "against a creature within 60 feet.",
        ["While your Archer constellation is active, you can make this "
         "attack as a Bonus Action on each of your turns."],
        _gate("spell"), f"Roll {arrow} Radiant damage.",
        group="Spells", requires_form="Starry Form: Archer", starry=True,
        spell={"name": "Starry Archer", "level": 0, "role": "Damage",
               "dice": dice, "add": wis, "expr": arrow, "step": None,
               "base_level": 0, "scales": False})))
    # Star Map: Guiding Bolt without a slot
    gb = spells.get("Guiding Bolt")
    star = _pool(pools, "Star Map")
    skip.add("Circle of the Stars: Star Map")
    if gb and star:
        part, option = spell_option(record, sheet, "Guiding Bolt", gb)
        if option:
            option["name"] = "Guiding Bolt (Star Map, free)"
            option["summary"] += ". Free with your Star Map (1 charge)."
            option["pool"] = star["key"]
            out.append((part, option))
    if level >= 6:
        skip.add("Circle of the Stars: Cosmic Omen")
        omen = _pool(pools, "Cosmic Omen")
        out.append(("Reaction", _card(
            "Cosmic Omen", "Add or subtract 1d6 from a D20 Test (30 ft.).",
            "Weal (rolled even): add 1d6 to the D20 Test. Woe (rolled odd): "
            "subtract 1d6 from it. Check your Long Rest roll. Roll a d6.",
            _paragraphs(_feature_text(record, "Cosmic Omen")),
            group="Reactions", pool=omen["key"] if omen else None)))


# ---------------------------------------------------------------------------
# Barbarian
# ---------------------------------------------------------------------------

def rage_damage(level):
    return 4 if level >= 16 else 3 if level >= 9 else 2


ALL_DAMAGE = ["Acid", "Bludgeoning", "Cold", "Fire", "Lightning",
              "Piercing", "Poison", "Slashing", "Thunder"]   # not Force,
                                                              # Necrotic,
                                                              # Psychic, Radiant


def _rage_forms(record, sheet, pools, pool, bonus, out):
    """Rage is a form: plain Rage, a Wild Heart animal, or Rage of the Gods.
    Each is a card; the one you use becomes your Current form."""
    level = _level(record)
    sub = record.get("subclass")
    mods = _mods(record)
    base_resist = ["Bludgeoning", "Piercing", "Slashing"]
    base_notes = ["Advantage on Strength checks and saves.",
                  "You can't cast spells or concentrate."]
    if sub == "Path of the World Tree":
        base_notes.append(f"Vitality Surge: gain {level} Temporary Hit "
                          "Points now. Each turn you may give another "
                          "creature within 10 ft. Temp HP: "
                          f"{bonus}d6.")
    if sub == "Path of the Berserker" and level >= 6:
        base_notes.append("Mindless Rage: immune to Charmed and Frightened.")
    if sub == "Path of the Zealot":
        base_notes.append(f"Divine Fury: the first creature you hit each "
                          f"turn takes +1d6 + {level // 2} Necrotic or "
                          "Radiant (your choice).")
        if level >= 6:
            base_notes.append("Fanatical Focus: once per Rage, reroll a "
                              f"failed save with +{bonus}.")
    animals = {
        "Bear": (["Resistance to every damage type except Force, Necrotic, "
                  "Psychic and Radiant."], ALL_DAMAGE),
        "Eagle": (["You can Disengage and Dash as a Bonus Action while "
                   "raging."], []),
        "Wolf": (["Your allies have Advantage on attacks against any enemy "
                  "within 5 feet of you."], []),
    }
    powers = {
        "Falcon": (["Fly Speed equal to your Speed (no armor)."], []),
        "Lion": (["Enemies within 5 ft. have Disadvantage on attacks "
                  "against anyone but you."], []),
        "Ram": (["You can knock a Large or smaller creature Prone with a "
                 "melee hit."], []),
    }
    variants = []          # (form name, notes, extra resist, beast?, pool2)
    if sub == "Path of the Wild Heart":
        if level >= 14:
            for a, (an, ar) in animals.items():
                for b, (bn, br) in powers.items():
                    variants.append((f"Rage: {a} + {b}", an + bn, ar + br,
                                     True, []))
        else:
            for a, (an, ar) in animals.items():
                variants.append((f"Rage: {a}", an, ar, True, []))
    else:
        variants.append(("Rage", [], [], False, []))
    if sub == "Path of the Zealot" and level >= 14:
        variants.append(("Rage of the Gods", [
            "Divine warrior form (1 minute): Fly Speed equal to your Speed "
            "and you can hover.",
            "Resistance to Necrotic, Psychic and Radiant damage."],
            ["Necrotic", "Psychic", "Radiant"], False, ["Rage of the Gods"]))
    for name, notes, extra, beast, pool2 in variants:
        resist = list(dict.fromkeys(base_resist + extra))
        all_notes = base_notes + notes
        card = _card(
            name, f"+{bonus} damage, resist physical"
            + (", plus " + ", ".join(notes[:1]).rstrip(".") if notes
               else "") + ". Uses 1 Rage charge.",
            "Enter your Rage (not in Heavy armor). No dice to roll. It "
            "becomes your Current form. While raging: resistance to "
            f"{', '.join(resist[:3])}"
            + (" and more" if len(resist) > 3 else "")
            + f"; +{bonus} damage on Strength attacks; Advantage on "
            "Strength checks and saves; no spells or concentration.",
            _paragraphs(_feature_text(record, "Rage")), pool=pool["key"],
            role="Defence", form=name, rage=True, beast=beast,
            extra_pools=[x for x in pool2 if _pool(pools, x)],
            adds_effect=_effect(
                name, "buff", resist=resist, notes=all_notes,
                desc=f"You are raging ({name}): you resist "
                     f"{', '.join(resist)}, add +{bonus} damage to Strength "
                     "attacks and have Advantage on Strength checks and "
                     "saves. No spells or concentration. It ends if you're "
                     "Incapacitated or don't attack or take damage."))
        out.append(("Bonus Action", card))
    if any(n == "Rage of the Gods" for n, *_ in variants):
        out.append(("Reaction", _card(
            "Revivification", f"Set an ally within 30 ft. to {level} HP "
            "instead of 0. Uses 1 Rage charge.",
            f"When a creature within 30 feet would drop to 0 Hit Points, "
            f"spend a Rage use to set its Hit Points to {level} instead. "
            "No dice to roll.",
            ["Revivification: when a creature within 30 feet of you would "
             "drop to 0 Hit Points, you can take a Reaction to expend a use "
             "of your Rage to instead change the target's Hit Points to a "
             "number equal to your Barbarian level."],
            group="Reactions", pool=pool["key"],
            requires_form="Rage of the Gods", role="Defence")))
    if any(n.startswith("Rage: Eagle") for n, *_ in variants):
        out.append(("Bonus Action", _card(
            "Eagle Rage: Dash and Disengage", "Dash and Disengage as one "
            "Bonus Action.", "Take both the Dash and Disengage actions. No "
            "dice to roll.", [], requires_form="Rage: Eagle", beast=True,
            role="Utility")))
    if sub == "Path of the World Tree":
        dc = 8 + mods["STR"] + sheet["prof"]
        if level >= 6:
            out.append(("Reaction", _card(
                "Branches of the Tree", f"DC {dc} Strength save or be "
                "pulled next to you.", f"A creature starting its turn "
                f"within 30 ft. of you makes a DC {dc} Strength save or is "
                "teleported next to you; you can then reduce its Speed to "
                "0.", _paragraphs(_feature_text(record,
                                                "Branches of the Tree")),
                group="Reactions", requires_form="Rage", role="Utility")))
        if level >= 14:
            out.append(("Bonus Action", _card(
                "Travel along the Tree", "Teleport up to 60 ft.", "Teleport "
                "up to 60 feet to a space you can see (150 ft. with allies "
                "once per Rage).",
                _paragraphs(_feature_text(record, "Travel along the Tree")),
                requires_form="Rage", role="Utility")))
    if sub == "Path of the Zealot":
        dice = _pool(pools, "Warrior of the Gods")
        if dice:
            out.append(("Bonus Action", _card(
                "Warrior of the Gods", f"Heal with d12s from a pool of "
                f"{dice['total']}.", "Spend dice from your pool, roll them "
                "(d12s) and regain that many Hit Points.",
                _paragraphs(_feature_text(record, "Warrior of the Gods")),
                pool=dice["key"], points=True, role="Defence")))


def _barbarian_cards(record, sheet, pools, out, skip):
    level = _level(record)
    pool = _pool(pools, "Rage")
    skip |= {"Rage", "Reckless Attack", "Rage of the Wilds",
             "Vitality of the Tree", "Branches of the Tree",
             "Travel along the Tree", "Warrior of the Gods"}
    bonus = rage_damage(level)
    if pool:
        _rage_forms(record, sheet, pools, pool, bonus, out)
    if level >= 2:
        out.append(("Action", _card(
            "Reckless Attack", "Advantage on Strength attacks; enemies get "
            "Advantage on you.",
            "Declare this on your first attack roll of the turn. Until the "
            "start of your next turn you have Advantage on attack rolls "
            "using Strength, but attack rolls against you have Advantage.",
            _paragraphs(_feature_text(record, "Reckless Attack")), free=True,
            adds_effect=_effect(
                "Reckless Attack", "buff", attack="adv", attackers="adv",
                desc="Until the start of your next turn you have Advantage "
                     "on Strength attack rolls, but attack rolls against "
                     "you have Advantage too."),
            role="Utility")))
    if level >= 9:
        dice = "2d10" if level >= 17 else "1d10"
        skip.add("Brutal Strike")
        out.append(("Action", _card(
            "Brutal Strike", f"Give up Advantage for +{dice} damage and an "
            "effect.",
            "If you use Reckless Attack, you can give up Advantage on one "
            f"Strength attack. On a hit it deals an extra {dice} damage of "
            "the weapon's type and one Brutal Strike effect.",
            _paragraphs(_feature_text(record, "Brutal Strike")), free=True,
            role="Utility")))


# ---------------------------------------------------------------------------
# Rogue
# ---------------------------------------------------------------------------

def sneak_dice(level):
    return (level + 1) // 2


def _rogue_cards(record, sheet, pools, out, skip):
    level = _level(record)
    skip |= {"Cunning Action", "Steady Aim", "Sneak Attack"}
    if level >= 2:
        for name, text, extra in (
                ("Dash", "Double your movement for the turn.", None),
                ("Disengage", "Your movement doesn't provoke Opportunity "
                              "Attacks this turn.", None),
                ("Hide", "Make a Dexterity (Stealth) check.", None)):
            summary = f"Cunning Action: {text}"
            if name == "Hide":
                bonus = next(s["bonus"] for s in sheet["skills"]
                             if s["name"] == "Stealth")
                intro = (f"Roll a d20 and add {bonus} ({signed(bonus)}) for "
                         "Stealth.")
            else:
                intro = "No dice to roll."
            out.append(("Bonus Action", _card(
                f"Cunning Action: {name}", summary, intro,
                ["Cunning Action lets you take the Dash, Disengage or Hide "
                 "action as a Bonus Action."], role="Utility")))
    sub = record.get("subclass")
    mods = _mods(record)
    if sub == "Soulknife" and level >= 3:
        skip.add("Psychic Blades")
        dex = mods["DEX"]
        hit = dex + sheet["prof"]
        for part, name, die, how in (
                ("Action", "Psychic Blade", "1d6",
                 "Manifest a Psychic Blade when you take the Attack action "
                 "or make an Opportunity Attack."),
                ("Bonus Action", "Psychic Blade (second blade)", "1d4",
                 "After attacking with a blade, make this attack with a "
                 "second blade if your other hand is free.")):
            out.append((part, _card(
                name, f"{signed(hit)} to hit, {plus(die, dex)} Psychic. "
                "Finesse, thrown 60/120 ft.",
                f"Roll a d20 and add {hit} ({signed(hit)}). {how}",
                ["The blade is a Simple Melee weapon with Finesse and "
                 "Thrown (60/120 ft.) and the Vex mastery. It vanishes "
                 "after it hits or misses."], _gate("attack"),
                f"Roll {plus(die, dex)} Psychic damage. (On a natural 20, "
                "roll the damage dice twice.)", group="Weapon attacks")))
        dice = _pool(pools, "Psionic Energy Dice")
        if level >= 9 and dice:
            out.append(("Bonus Action", _card(
                "Psychic Teleportation", "Throw a blade and teleport up to "
                "10 ft. x the die roll. Uses 1 Psionic Energy Die.",
                "Roll a Psionic Energy Die. Teleport to an unoccupied space "
                "you can see up to 10 times the number rolled, in feet.",
                _paragraphs(_feature_text(record, "Soul Blades")),
                pool=dice["key"], role="Utility")))
    if sub == "Thief" and level >= 3:
        skip.add("Fast Hands")
        bonus = next(x["bonus"] for x in sheet["skills"]
                     if x["name"] == "Sleight of Hand")
        out.append(("Bonus Action", _card(
            "Fast Hands", f"Sleight of Hand {signed(bonus)}, or Utilize an "
            "object.", f"Roll a d20 and add {bonus} ({signed(bonus)}) for "
            "Sleight of Hand, or just use an object.",
            _paragraphs(_feature_text(record, "Fast Hands")), role="Utility")))
    if level >= 3:
        out.append(("Bonus Action", _card(
            "Steady Aim", "Advantage on your next attack this turn.",
            "You must not have moved this turn. You give yourself Advantage "
            "on your next attack roll this turn, and your Speed becomes 0.",
            _paragraphs(_feature_text(record, "Steady Aim")),
            role="Utility", adds_effect=_effect(
                "Steady Aim", "buff", attack="adv", speed0=True,
                desc="Advantage on your next attack roll this turn. Your "
                     "Speed is 0 until the end of this turn."))))


# ---------------------------------------------------------------------------
# Monk
# ---------------------------------------------------------------------------

def _monk_cards(record, sheet, pools, out, skip):
    level = _level(record)
    if level < 2:
        return
    focus = _pool(pools, "Focus Points")
    mods = _mods(record)
    dc = 8 + mods["WIS"] + sheet["prof"]
    die = str(class_row("Monk", level).get("Martial Arts", "1d6"))
    fkey = focus["key"] if focus else None
    if active_form(record) == "Cloak of Shadows":
        fkey = None                      # Shadow Flurry costs nothing
    skip |= {"Monk’s Focus", "Martial Arts", "Deflect Attacks",
             "Stunning Strike", "Unarmored Movement", "Uncanny Metabolism"}
    strike = max(mods["STR"], mods["DEX"])
    to_hit = strike + sheet["prof"]
    out.append(("Bonus Action", _card(
        "Flurry of Blows", f"Two Unarmed Strikes: {signed(to_hit)} to hit, "
        f"{plus(die, strike)} each. Uses 1 Focus Point.",
        f"Make two Unarmed Strikes. For each, roll a d20 and add {to_hit} "
        f"({signed(to_hit)}).",
        ["You can expend 1 Focus Point to make two Unarmed Strikes as a "
         "Bonus Action."], _gate("attack"),
        f"Roll {plus(die, strike)} Bludgeoning damage for each strike that "
        "hit. (Natural 20: roll the damage dice twice.)",
        group="Weapon attacks", pool=fkey)))
    out.append(("Bonus Action", _card(
        "Patient Defense", "Disengage free, or 1 Focus Point for Disengage "
        "and Dodge.", "Take the Disengage action as a Bonus Action. If you "
        "spent a Focus Point, take Disengage and Dodge.",
        ["Patient Defense: Disengage as a Bonus Action. Alternatively, "
         "expend 1 Focus Point to take both Disengage and Dodge."],
        role="Defence", adds_effect=_effect(
            "Dodging", "buff", attackers="dis", save_adv=["DEX"],
            desc="You took the Dodge action: attack rolls against you "
                 "have Disadvantage until your next turn."))))
    out.append(("Bonus Action", _card(
        "Step of the Wind", "Dash free, or 1 Focus Point for Disengage and "
        "double jump distance.", "Take the Dash action as a Bonus Action. If "
        "you spent a Focus Point, also Disengage and double your jump "
        "distance.",
        _paragraphs(_feature_text(record, "Monk’s Focus"))[-1:],
        role="Utility")))
    if level >= 3:
        deflect = f"1d10 + {mods['DEX']} + {level}"
        out.append(("Reaction", _card(
            "Deflect Attacks", f"Reduce damage by {deflect}.",
            f"When an attack hits you for Bludgeoning, Piercing or Slashing "
            f"damage, roll {deflect} and subtract it from the damage. If it "
            "drops to 0, you may spend 1 Focus Point to redirect the force "
            f"(DC {dc} Dexterity save, two rolls of {die} + {mods['DEX']}).",
            _paragraphs(_feature_text(record, "Deflect Attacks")),
            group="Reactions", role="Defence")))
    if level >= 5:
        out.append(("Action", _card(
            "Stunning Strike", f"DC {dc} Constitution save. Uses 1 Focus "
            "Point.", "Once per turn when you hit with a Monk weapon or an "
            f"Unarmed Strike, spend 1 Focus Point. The target makes a DC "
            f"{dc} Constitution save.",
            _paragraphs(_feature_text(record, "Stunning Strike")),
            _gate("save"), "On a failed save: Stunned until the start of "
            "your next turn. On a success: its Speed is halved and the next "
            "attack against it has Advantage.", pool=fkey, role=None)))
    if record.get("subclass") == "Warrior of Mercy" and level >= 3:
        skip.add("Hand of Healing")
        out.append(("Bonus Action", _card(
            "Hand of Healing", f"Heal {plus(die, mods['WIS'])}. 1 Focus "
            "Point.", f"Spend 1 Focus Point: touch a creature and heal "
            f"{plus(die, mods['WIS'])} Hit Points.",
            _paragraphs(_feature_text(record, "Hand of Healing")),
            pool=fkey, role="Defence")))


# ---------------------------------------------------------------------------
# Paladin
# ---------------------------------------------------------------------------

def _paladin_cards(record, sheet, pools, spells, out, skip):
    level = _level(record)
    skip |= {"Lay On Hands", "Paladin’s Smite"}
    layon = _pool(pools, "Lay On Hands")
    if layon:
        out.append(("Bonus Action", _card(
            "Lay On Hands", f"Heal from a pool of {layon['total']} HP.",
            "Touch a creature and spend as many points from your pool as "
            "you like to heal that many Hit Points. Or spend 5 points to "
            "end the Poisoned condition.",
            _paragraphs(_feature_text(record, "Lay On Hands")),
            pool=layon["key"], points=True, role="Defence")))
    if level >= 2:
        smite = spells.get("Divine Smite")
        free = _pool(pools, "Paladin’s Smite")
        if smite and free:
            part, option = spell_option(record, sheet, "Divine Smite", smite)
            if option:
                option["name"] = "Divine Smite (free)"
                option["summary"] += " Free once per Long Rest."
                option["pool"] = free["key"]
                out.append((part, option))
    if level >= 6:
        skip.add("Aura of Protection")


# ---------------------------------------------------------------------------
# Ranger
# ---------------------------------------------------------------------------

def _companion_strike(record, sheet, out):
    """Beast Master: commanding the Primal Companion's Beast's Strike."""
    level = _level(record)
    text = _feature_text(record, "Primal Companion")
    choice = str(_choice(record, "companion") or "")
    kind = next((k for k in ("Sea", "Sky", "Land") if k in choice), "Land")
    seg = re.search(rf"Beast of the {kind}\n\n(.*?)(?=Beast of the "
                    r"(?:Land|Sea|Sky)\n\n|\Z)", text, re.S)
    line = re.search(r"Beast’s Strike\. (.*)", seg.group(1)) if seg else None
    hit = re.search(r"Hit: (\d+d\d+) \+ (\d+) plus your Wisdom modifier "
                    r"([^()]*?) damage", line.group(1)) if line else None
    if not hit:
        return
    wis = _mods(record)["WIS"]
    atk = sheet["spell"]["attack"] if sheet.get("spell") else sheet["prof"] + wis
    dice, flat = hit.group(1), int(hit.group(2)) + wis
    types = re.sub(r",\s*,", ",", hit.group(3).strip().replace(" or ", ", "))
    expr = plus(dice, flat)
    more = []
    if level >= 7:
        more.append("Exceptional Training: its hits can deal Force damage "
                    "instead.")
    if level >= 11:
        more.append("Bestial Fury: it can use Beast's Strike twice, and the "
                    "first hit each turn on your Hunter's Mark target adds "
                    "the spell's bonus damage as Force.")
    detail = [f"Beast of the {kind}. Beast's Strike. {line.group(1)}"] + more
    for part, name, how in (
            ("Action", "Command Beast: Beast's Strike (instead of one of "
             "your attacks)", "Give up one of your attacks from the Attack "
             "action to have your beast make its Beast's Strike."),
            ("Bonus Action", "Command Beast: Beast's Strike (Bonus Action)",
             "Use your Bonus Action to command your beast to make its "
             "Beast's Strike.")):
        out.append((part, _card(
            name, f"{signed(atk)} to hit, {expr} {types}",
            f"Roll a d20 and add {atk} ({signed(atk)}), your spell attack "
            f"modifier, for the beast. {how}", detail, _gate("attack"),
            f"Roll {expr} {types} damage (the type you chose for your "
            "beast). (On a natural 20, roll the damage dice twice.)",
            group="Weapon attacks", beast=True)))


def _ranger_cards(record, sheet, pools, spells, out, skip):
    skip.add("Favored Enemy")
    if record.get("subclass") == "Beast Master" and _level(record) >= 3:
        skip.add("Primal Companion")
        _companion_strike(record, sheet, out)
    if record.get("subclass") == "Hunter" and _level(record) >= 15:
        skip.add("Superior Hunter’s Defense")
        out.append(("Reaction", _card(
            "Superior Hunter's Defense", "Resist the damage you just took "
            "(and that type) until the end of the turn.", "When you take "
            "damage, gain Resistance to it and to any other damage of the "
            "same type until the end of the current turn. No dice to roll.",
            _paragraphs(_feature_text(record, "Superior Hunter’s Defense")),
            group="Reactions", role="Defence")))
    pool = _pool(pools, "Favored Enemy")
    mark = spells.get("Hunter’s Mark") or spells.get("Hunter's Mark")
    if pool and mark:
        part, option = spell_option(record, sheet, "Hunter's Mark", mark)
        if option is None:
            part, option = spell_option(record, sheet, "Hunter’s Mark", mark)
        if option:
            option["name"] = "Hunter's Mark (Favored Enemy, free)"
            option["summary"] = ("Mark a target: +1d6 Force damage on your "
                                 "weapon hits. Free: uses 1 Favored Enemy "
                                 "charge.")
            option["intro"] = ("No dice to roll. Mark one creature you can "
                               "see within 90 feet. Concentration.")
            option["gate"], option["damage"] = None, None
            option["pool"] = pool["key"]
            option["spell"] = None
            option["adds_effect"] = _effect(
                "Hunter's Mark", "buff",
                notes=["Your weapon hits on the marked target deal an extra "
                       "1d6 Force damage. You know where it is."],
                desc="You marked a target. Your weapon attacks against it "
                     "deal an extra 1d6 Force damage. Concentration.")
            option["group"] = "Class features"
            out.append((part, option))


# ---------------------------------------------------------------------------
# Fighter
# ---------------------------------------------------------------------------

def _fighter_cards(record, sheet, pools, out, skip):
    level = _level(record)
    skip |= {"Second Wind"}
    heal = f"1d10 + {level}"
    pool = _pool(pools, "Second Wind")
    out.append(("Bonus Action", _card(
        "Second Wind", f"Heal {heal}. Uses 1 Second Wind charge.",
        f"Roll {heal} and regain that many Hit Points.",
        _paragraphs(_feature_text(record, "Second Wind")),
        pool=pool["key"] if pool else None, role="Defence")))
    if record.get("subclass") != "Battle Master":
        return
    skip |= {"Battle Master: Combat Superiority"}
    dice = _pool(pools, "Superiority Dice")
    if not dice:
        return
    die = superiority_die(level)
    mods = _mods(record)
    dc = 8 + sheet["prof"] + max(mods["STR"], mods["DEX"])
    known = _choice(record, "maneuvers") or []
    data = CLASS_DATA["Fighter"].get("options", {}).get("maneuvers", [])
    for maneuver in data:
        if known and maneuver["name"] not in known:
            continue
        text = maneuver["text"]
        first = text.split("\n\n")[0]
        if re.search(r"\bReaction\b|you can use your Reaction|"
                     r"as a Reaction", first):
            part, group = "Reaction", "Reactions"
        elif re.search(r"Bonus Action", first):
            part, group = "Bonus Action", "Class features"
        else:
            part, group = "Action", "Class features"
        save = re.search(r"(\w+) saving throw", text)
        intro = (f"Spend one Superiority Die and roll a {die}. "
                 + (f"The save DC is {dc}. " if save else "")
                 + "Follow the description below.")
        out.append((part, _card(
            f"Maneuver: {maneuver['name']}",
            f"{first[:100].rstrip()}{'...' if len(first) > 100 else ''} "
            f"Uses 1 Superiority Die ({die}).",
            intro, _paragraphs(text), group=group, pool=dice["key"])))


# ---------------------------------------------------------------------------
# Sorcerer
# ---------------------------------------------------------------------------

def _sorcerer_cards(record, sheet, pools, out, skip):
    level = _level(record)
    skip |= {"Innate Sorcery", "Metamagic", "Font of Magic"}
    innate = _pool(pools, "Innate Sorcery")
    dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
    if innate:
        out.append(("Bonus Action", _card(
            "Innate Sorcery", f"+1 spell save DC (now {dc + 1}) and "
            "Advantage on Sorcerer spell attacks for 1 minute.",
            "Activate for 1 minute. Your sorcerer spell save DC goes up "
            "by 1 and you have Advantage on attack rolls of Sorcerer "
            "spells.",
            _paragraphs(_feature_text(record, "Innate Sorcery")),
            pool=innate["key"], adds_effect=_effect(
                "Innate Sorcery", "buff",
                notes=[f"Sorcerer spell save DC is {dc + 1}.",
                       "Advantage on attack rolls of Sorcerer spells."],
                desc="For 1 minute your Sorcerer spell save DC is 1 higher "
                     "and you have Advantage on attack rolls of Sorcerer "
                     "spells."))))
        out.append(("Bonus Action", _card(
            "End Innate Sorcery", "Stop. No action needed.",
            "Your Innate Sorcery ends.", [], free=True,
            removes_effect="Innate Sorcery",
            requires_effect="Innate Sorcery")))
    points = _pool(pools, "Sorcery Points")
    for meta in CLASS_DATA["Sorcerer"].get("options", {}).get(
            "metamagic", []):
        chosen = _choice(record, "metamagic") or []
        if chosen and meta["name"] not in chosen:
            continue
        cost = re.search(r"(\d+) Sorcery Point", meta.get("cost", "")
                         + " " + meta["text"])
        n = int(cost.group(1)) if cost else 1
        out.append(("Bonus Action", _card(
            f"Metamagic: {meta['name']}",
            f"{meta['text'].split('.')[0][:100]}. Costs {n} Sorcery Point"
            f"{'s' if n != 1 else ''}.",
            f"Use this while casting a spell. Spend {n} Sorcery Point"
            f"{'s' if n != 1 else ''}. No dice to roll unless the text "
            "says.", _paragraphs(meta["text"]), free=True,
            pool=points["key"] if points else None, cost=n)))


# ---------------------------------------------------------------------------
# Warlock, Wizard, Cleric, Bard
# ---------------------------------------------------------------------------

def _warlock_cards(record, sheet, pools, out, skip, spells=None):
    spells = spells or {}
    sub = record.get("subclass")
    level = _level(record)
    cha = _mods(record)["CHA"]
    if sub == "Celestial Patron" and level >= 3:
        pool = _pool(pools, "Healing Light")
        skip.add("Celestial Patron: Healing Light")
        if pool:
            out.append(("Bonus Action", _card(
                "Healing Light", f"Heal using d6s from a pool of "
                f"{pool['total']}.",
                f"Spend up to {max(1, cha)} dice from your pool, roll them "
                "(d6s) and heal that much to a creature within 60 feet.",
                _paragraphs(_feature_text(record, "Healing Light")),
                pool=pool["key"], points=True, role="Defence")))
    if sub == "Fiend Patron" and level >= 3:
        skip.add("Fiend Patron: Dark One’s Blessing")
        out.append(("Reaction", _card(
            "Dark One’s Blessing", f"Gain {cha + level} Temporary HP when "
            "you reduce a creature to 0 HP.",
            f"When you reduce an enemy to 0 Hit Points, gain {cha + level} "
            "Temporary Hit Points (Charisma modifier + Warlock level). No "
            "dice to roll.",
            _paragraphs(_feature_text(record, "Dark One’s Blessing")),
            free=True, group="Reactions", role="Defence")))

    # ---- other patron features ----
    dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
    steps = _pool(pools, "Steps of the Fey")
    if sub == "Archfey Patron" and level >= 3:
        skip.add("Steps of the Fey")
        mist = spells.get("Misty Step")
        if mist:
            part, option = spell_option(record, sheet, "Misty Step", mist)
            if option:
                option.update(
                    name="Misty Step (Steps of the Fey, free)",
                    group="Class features", spell=None, role="Utility",
                    pool=steps["key"] if steps else None)
                option["detail"] = option["detail"] + [
                    "Refreshing Step: after you teleport, you or a creature "
                    "within 10 ft. gains 1d10 Temporary Hit Points.",
                    f"Taunting Step: creatures within 5 ft. of where you "
                    f"were make a DC {dc} Wisdom save or have Disadvantage "
                    "on attacks against anyone but you."]
                out.append((part, option))
        if level >= 6:
            out.append(("Bonus Action", _card(
                "Disappearing Step", "Misty Step, then Invisible until the "
                "start of your next turn.", "Cast Misty Step with Steps of "
                "the Fey and add this effect. You have the Invisible "
                "condition until the start of your next turn or until just "
                "after you attack, deal damage or cast a spell.",
                _paragraphs(_feature_text(record, "Misty Escape")),
                pool=steps["key"] if steps else None, role="Utility",
                form="Disappearing Step", look=("🌫️", "#7E57C2"),
                adds_effect=_effect(
                    "Disappearing Step", "buff",
                    notes=["You are Invisible until the start of your next "
                           "turn or until just after you attack, deal "
                           "damage or cast a spell."],
                    desc="You are Invisible until the start of your next "
                         "turn or until you attack, deal damage or cast a "
                         "spell."))))
            out.append(("Reaction", _card(
                "Misty Escape", "Cast Misty Step when you take damage.",
                "In response to taking damage, cast Misty Step.",
                _paragraphs(_feature_text(record, "Misty Escape")),
                group="Reactions", pool=steps["key"] if steps else None,
                role="Defence")))
        skip |= {"Misty Escape"}
    if sub == "Fiend Patron":
        if level >= 6:
            luck = _pool(pools, "Dark One’s Own Luck")
            skip.add("Dark One’s Own Luck")
            out.append(("Reaction", _card(
                "Dark One's Own Luck", "Add 1d10 to an ability check or "
                "saving throw.", "After you see the d20 roll, roll 1d10 "
                "and add it. No action needed.",
                _paragraphs(_feature_text(record, "Dark One’s Own Luck")),
                group="Reactions", free=True,
                pool=luck["key"] if luck else None, role="Utility")))
        if level >= 14:
            hurl = _pool(pools, "Hurl Through Hell")
            skip.add("Hurl Through Hell")
            out.append(("Action", _card(
                "Hurl Through Hell", f"DC {dc} Charisma save or 8d10 "
                "Psychic and Incapacitated.", "Once per turn when you hit "
                f"a creature, it makes a DC {dc} Charisma saving throw.",
                _paragraphs(_feature_text(record, "Hurl Through Hell")),
                _gate("save"), "On a failed save the target takes 8d10 "
                "Psychic damage (not if it's a Fiend) and is Incapacitated "
                "until the end of your next turn.", free=True,
                pool=hurl["key"] if hurl else None)))
    if sub == "Great Old One Patron" and level >= 3:
        skip.add("Awakened Mind")
        out.append(("Bonus Action", _card(
            "Awakened Mind", "Telepathy with a creature within 30 ft.",
            "Choose a creature you can see within 30 feet. You can talk to "
            "each other telepathically.",
            _paragraphs(_feature_text(record, "Awakened Mind")),
            role="Utility")))
    if sub == "Celestial Patron" and level >= 14:
        sv = _pool(pools, "Searing Vengeance")
        skip.add("Searing Vengeance")
        out.append(("Reaction", _card(
            "Searing Vengeance", f"Save a creature at 0 HP; radiant burst "
            f"2d8 + {cha}.", "When you or an ally within 60 feet is about "
            "to make a Death Saving Throw, the creature regains half its "
            f"maximum Hit Points. Others within 30 feet take 2d8 + {cha} "
            "Radiant and are Blinded until the end of the turn.",
            _paragraphs(_feature_text(record, "Searing Vengeance")),
            group="Reactions", pool=sv["key"] if sv else None,
            role="Defence")))
    # ---- invocations that change how you look ----
    chosen = " | ".join(str(i) for i in (_choice(record, "invocations")
                                          or []))
    for invocation, spell, form, look in (
            ("Master of Myriad Forms", "Alter Self", "Alter Self",
             ("🦎", "#2E7D32")),
            ("Mask of Many Faces", "Disguise Self", "Disguise Self",
             ("🎭", "#6A1B9A")),
            ("One with Shadows", "Invisibility", "Invisibility",
             ("🌫️", "#78909C"))):
        info = spells.get(spell)
        if invocation not in chosen or not info:
            continue
        skip.add(invocation)
        part, option = spell_option(record, sheet, spell, info)
        if not option:
            continue
        first = info["text"][0] if info.get("text") else ""
        option.update(
            name=f"{spell} ({invocation}, free)", group="Class features",
            spell=None, role="Utility", form=form, look=look,
            adds_effect=_effect(form, "buff", notes=[first],
                                desc=f"{spell}: {first}"))
        out.append((part, option))


def _wizard_cards(record, sheet, pools, out, skip):
    sub = record.get("subclass")
    level = _level(record)
    if sub == "Diviner" and level >= 3:
        pool = _pool(pools, "Portent")
        skip.add("Diviner: Portent")
        out.append(("Reaction", _card(
            "Portent", "Replace a roll with a die rolled at a Long Rest.",
            "After a long rest you rolled Portent dice. When a creature "
            "you can see makes a D20 Test, replace the roll with one of "
            "your Portent dice. Cross it off. No action needed.",
            _paragraphs(_feature_text(record, "Portent")), free=True,
            group="Reactions", pool=pool["key"] if pool else None,
            role="Utility")))
    if sub == "Abjurer" and level >= 3:
        ward = _pool(pools, "Arcane Ward")
        skip.add("Abjurer: Arcane Ward")
        if ward:
            out.append(("Reaction", _card(
                "Arcane Ward", f"A ward that absorbs up to {ward['total']} "
                "damage.", "When you're damaged, the ward's hit points "
                "absorb the damage first (track the points yourself with the "
                "number field).",
                _paragraphs(_feature_text(record, "Arcane Ward")),
                free=True, group="Reactions", pool=ward["key"],
                points=True, role="Defence")))
    if sub == "Abjurer" and level >= 6:
        skip.add("Projected Ward")
        out.append(("Reaction", _card(
            "Projected Ward", "Your Arcane Ward absorbs damage dealt to "
            "someone within 30 ft.", "When a creature you can see within "
            "30 feet takes damage, your Arcane Ward absorbs it instead "
            "(track the ward's points on the Arcane Ward card).",
            _paragraphs(_feature_text(record, "Projected Ward")),
            group="Reactions", role="Defence")))
    if sub == "Illusionist" and level >= 10:
        iself = _pool(pools, "Illusory Self")
        skip.add("Illusory Self")
        out.append(("Reaction", _card(
            "Illusory Self", "An attack that hits you misses instead.",
            "When a creature hits you with an attack roll, an illusory "
            "duplicate makes the attack miss. No dice to roll.",
            _paragraphs(_feature_text(record, "Illusory Self")),
            group="Reactions", pool=iself["key"] if iself else None,
            role="Defence")))
    if sub == "Evoker" and level >= 14:
        skip.add("Overchannel")
        out.append(("Action", _card(
            "Overchannel", "Deal maximum damage with a level 1 to 5 "
            "Wizard spell.", "When you cast a damaging Wizard spell with a "
            "slot of level 1 to 5, deal maximum damage with it this turn. "
            "The first time is free; after that you take 2d12 Necrotic per "
            "slot level (+1d12 each further time) before a Long Rest.",
            _paragraphs(_feature_text(record, "Overchannel")), free=True,
            role="Damage" if False else "Utility")))


def _cleric_cards(record, sheet, pools, out, skip):
    level = _level(record)
    skip |= {"Blessed Strikes", "Sear Undead"}
    sub = record.get("subclass")
    cd = _pool(pools, "Channel Divinity")
    key = cd["key"] if cd else None
    if sub == "Life Domain" and level >= 3:
        skip.add("Preserve Life")
        out.append(("Action", _card(
            "Preserve Life", f"Divide {5 * level} HP among Bloodied "
            "creatures within 30 ft. Uses 1 Channel Divinity charge.",
            f"Divide up to {5 * level} Hit Points among Bloodied creatures "
            "within 30 feet. Nobody goes above half their maximum.",
            _paragraphs(_feature_text(record, "Preserve Life")), pool=key,
            role="Defence")))
    if sub == "War Domain" and level >= 3:
        skip.add("Guided Strike")
        out.append(("Reaction", _card(
            "Guided Strike", "+10 to a missed attack (you or a creature "
            "within 30 ft.). Uses 1 Channel Divinity charge.",
            "When you or a creature within 30 feet misses an attack roll, "
            "give that roll a +10 bonus. For another creature, this uses "
            "your Reaction.",
            _paragraphs(_feature_text(record, "Guided Strike")),
            group="Reactions", pool=key, role="Utility")))


def _bard_cards(record, sheet, pools, out, skip):
    level = _level(record)
    pool = _pool(pools, "Bardic Inspiration")
    die = bardic_die(level)
    skip.add("Bardic Inspiration")
    out.append(("Bonus Action", _card(
        "Bardic Inspiration", f"Give a creature a {die} inspiration die.",
        f"Choose a creature other than yourself within 60 feet. For 1 hour "
        f"it can roll a {die} and add it to one D20 Test after seeing the "
        "roll.", _paragraphs(_feature_text(record, "Bardic Inspiration")),
        pool=pool["key"] if pool else None, role="Utility")))
    sub = record.get("subclass")
    mods = _mods(record)
    if sub == "College of Glamour":
        skip.add("Mantle of Inspiration")
        out.append(("Bonus Action", _card(
            "Mantle of Inspiration", f"Up to {max(1, mods['CHA'])} allies "
            f"gain 2 x a {die} Temp HP and move free. Uses 1 Bardic "
            "Inspiration.", f"Roll a {die}. Up to {max(1, mods['CHA'])} "
            "creatures within 60 ft. gain Temporary Hit Points equal to "
            "twice the number rolled, then each can use its Reaction to "
            "move up to its Speed.",
            _paragraphs(_feature_text(record, "Mantle of Inspiration")),
            pool=pool["key"] if pool else None, role="Defence")))
    if sub == "College of Lore":
        skip.add("Cutting Words")
        out.append(("Reaction", _card(
            "Cutting Words", f"Subtract a {die} from a creature's roll "
            "(60 ft.). Uses 1 Bardic Inspiration.",
            f"Roll a {die} and subtract it from the damage roll, ability "
            "check or attack roll.",
            _paragraphs(_feature_text(record, "Cutting Words")),
            group="Reactions", pool=pool["key"] if pool else None,
            role="Utility")))
    if sub == "College of Dance" and level >= 6:
        skip.add("Inspiring Movement")
        out.append(("Reaction", _card(
            "Inspiring Movement", "Move half your Speed, and an ally "
            "too. Uses 1 Bardic Inspiration.", "When an enemy ends its "
            "turn within 5 feet, move up to half your Speed, then an ally "
            "within 30 ft. moves up to half theirs. No Opportunity "
            "Attacks.", _paragraphs(_feature_text(record,
                                                   "Inspiring Movement")),
            group="Reactions", pool=pool["key"] if pool else None,
            role="Utility")))
    if sub == "College of Valor" and level >= 3:
        skip.add("College of Valor: Combat Inspiration")
    if level >= 7:
        skip.add("Countercharm")


# ---------------------------------------------------------------------------
# other classes that change form
# ---------------------------------------------------------------------------

def _form_cards(record, sheet, pools, spells, out, skip):
    level = _level(record)
    mods = _mods(record)
    sub = record.get("subclass")
    cls_is = lambda name: record.get("class") == name

    def form_card(feature, form, summary, notes, resist=(), pool_name=None,
                  role="Utility", min_level=1, part="Bonus Action",
                  entry_extra=None, **extra):
        text = _feature_text(record, feature)
        if not text:
            return False
        skip.add(feature)
        pool = _pool(pools, pool_name or feature)
        card = _card(
            form, summary + (f" Uses 1 {pool['name']} charge." if pool
                             and not extra.get("points") else ""),
            f"You take on this form: {form}. No dice to roll. It becomes "
            "your Current form and unlocks its extra actions.", _paragraphs(text),
            pool=pool["key"] if pool else None, form=form, role=role,
            adds_effect=_effect(form, "buff", notes=list(notes),
                                resist=list(resist),
                                desc=" ".join(notes),
                                **(entry_extra or {})), **extra)
        out.append((part, card))
        return True

    if sub == "Draconic Sorcery" and level >= 14:
        form_card("Dragon Wings", "Dragon Wings",
                  "Draconic wings: Fly Speed 60 ft. for 1 hour.",
                  ["You have draconic wings and a Fly Speed of 60 feet."],
                  look=("🐉", "#00897B"))
    if sub == "Clockwork Sorcery":
        cha = max(1, mods["CHA"])
        sp = _pool(pools, "Sorcery Points")
        if level >= 3:
            rb = _pool(pools, "Restore Balance")
            skip.add("Restore Balance")
            out.append(("Reaction", _card(
                "Restore Balance", "Cancel Advantage or Disadvantage on a "
                "creature's d20 (60 ft.).", "When a creature you can see "
                "within 60 feet is about to roll a d20 with Advantage or "
                "Disadvantage, the roll is made normally.",
                _paragraphs(_feature_text(record, "Restore Balance")),
                group="Reactions", pool=rb["key"] if rb else None,
                role="Utility")))
        if level >= 6 and sp:
            skip.add("Bastion of Law")
            out.append(("Action", _card(
                "Bastion of Law", "Spend 1 to 5 Sorcery Points: a ward of "
                "that many d8s.", "Create a ward on yourself or a creature "
                "within 30 feet with that many d8s. When it takes damage "
                "it can spend dice and reduce the damage by their total.",
                _paragraphs(_feature_text(record, "Bastion of Law")),
                pool=sp["key"], points=True, role="Defence")))
        if level >= 14:
            form_card("Trance of Order", "Trance of Order",
                      "1 minute: attacks against you can't have Advantage; "
                      "a d20 of 9 or less counts as 10.",
                      ["Attack rolls against you can't benefit from "
                       "Advantage.",
                       "On any D20 Test, treat a roll of 9 or lower as a "
                       "10."], role="Defence", look=("⚙️", "#546E7A"))
    if sub == "Wild Magic Sorcery":
        sp = _pool(pools, "Sorcery Points")
        if level >= 3:
            skip.add("Tides of Chaos")
            out.append(("Action", _card(
                "Tides of Chaos", "Advantage on one D20 Test (before you "
                "roll).", "Give yourself Advantage on one D20 Test before "
                "you roll. You can't use it again until you cast a Sorcerer "
                "spell with a slot (that triggers a Wild Magic Surge) or "
                "finish a Long Rest.",
                _paragraphs(_feature_text(record, "Tides of Chaos")),
                free=True, role="Utility")))
        if level >= 6 and sp:
            skip.add("Bend Luck")
            out.append(("Reaction", _card(
                "Bend Luck", "Add or subtract 1d4 from another creature's "
                "d20. Costs 1 Sorcery Point.", "Roll 1d4 and apply it as a "
                "bonus or a penalty (your choice) to the d20 roll.",
                _paragraphs(_feature_text(record, "Bend Luck")),
                group="Reactions", pool=sp["key"], role="Utility")))
    if sub == "Aberrant Sorcery" and level >= 14:
        points = _pool(pools, "Sorcery Points")
        if points:
            skip.add("Revelation in Flesh")
            out.append(("Bonus Action", _card(
                "Revelation in Flesh", "Spend 1+ Sorcery Points for body "
                "changes for 10 minutes.",
                "Choose how many Sorcery Points to spend. For each point, "
                "pick a benefit (swimming, flying, seeing the invisible or "
                "squeezing through gaps).",
                _paragraphs(_feature_text(record, "Revelation in Flesh")),
                pool=points["key"], points=True, form="Revelation in Flesh",
                role="Utility", look=("👁️", "#7B1FA2"), adds_effect=_effect(
                    "Revelation in Flesh", "buff",
                    notes=["Your body is altered for 10 minutes: Swim Speed "
                           "twice your Speed, Fly Speed equal to your Speed, "
                           "see Invisible creatures within 60 ft., or squeeze "
                           "through 1 inch gaps (one per point spent)."],
                    desc="Your body is magically altered for 10 minutes "
                         "with the benefits you chose."))))
    if sub == "Soulknife" and level >= 13 and cls_is("Rogue"):
        form_card("Psychic Veil", "Psychic Veil",
                  "Invisible for 1 hour (ends when you deal damage or force "
                  "a save).",
                  ["You have the Invisible condition for 1 hour.",
                   "It ends right after you deal damage to a creature or "
                   "force a creature to make a saving throw."],
                  part="Action", look=("👻", "#78909C"))
    if cls_is("Wizard") and sub == "Diviner" and level >= 10:
        eye = ("👁️", "#3949AB")
        for benefit, note in (
                ("Darkvision", "You have Darkvision with a range of 120 "
                               "feet."),
                ("Greater Comprehension", "You can read any language."),
                ("See Invisibility", "You can cast See Invisibility without "
                                     "a spell slot.")):
            form_card("The Third Eye", f"The Third Eye: {benefit}",
                      f"{note} Lasts until you start a Short or Long Rest.",
                      [note], look=eye)
    if cls_is("Ranger") and level >= 14:
        form_card("Nature’s Veil", "Nature's Veil",
                  "Invisible until the end of your next turn.",
                  ["You have the Invisible condition until the end of your "
                   "next turn."], look=("🍃", "#43A047"))
    if cls_is("Paladin") and level >= 3:
        dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
        cha = max(1, mods["CHA"])
        if sub == "Oath of Devotion":
            form_card("Sacred Weapon", "Sacred Weapon",
                      f"10 minutes: +{cha} to hit with one melee weapon, "
                      "its damage can be Radiant.",
                      [f"+{cha} to attack rolls with the imbued weapon.",
                       "Each hit can deal its normal damage type or "
                       "Radiant. The weapon sheds Bright Light (20 ft.)."],
                      pool_name="Channel Divinity", part="Action", free=True,
                      look=("✨", "#FFD54F"))
        if sub == "Oath of Vengeance":
            if form_card("Vow of Enmity", "Vow of Enmity",
                         "1 minute: Advantage on attacks against one "
                         "creature within 30 ft.",
                         ["You have Advantage on attack rolls against the "
                          "creature you vowed enmity against. If it drops "
                          "to 0 HP, move the vow to another creature within "
                          "30 feet."], pool_name="Channel Divinity",
                         part="Action", free=True, role="Utility",
                         look=("🎯", "#B71C1C"),
                         entry_extra={"attack": "adv"}) and level >= 15:
                out.append(("Reaction", _card(
                    "Soul of Vengeance", "Melee attack against a creature "
                    "under your Vow after it attacks.", "When a creature "
                    "under your Vow of Enmity hits or misses with an attack "
                    "roll, make a melee attack against it if it's in range.",
                    [], group="Reactions", requires_form="Vow of Enmity",
                    role="Utility", look=("🎯", "#B71C1C"))))
        if sub == "Oath of Glory":
            form_card("Peerless Athlete", "Peerless Athlete",
                      "1 hour: Advantage on Athletics and Acrobatics, +10 "
                      "ft. to jumps.",
                      ["Advantage on Strength (Athletics) and Dexterity "
                       "(Acrobatics) checks.",
                       "Long and High Jumps go 10 feet further."],
                      pool_name="Channel Divinity", role="Utility",
                      look=("🏅", "#EF6C00"))
        if sub == "Oath of the Ancients":
            cd = _pool(pools, "Channel Divinity")
            skip.add("Nature’s Wrath")
            out.append(("Action", _card(
                "Nature's Wrath", f"DC {dc} Strength save or Restrained for "
                "1 minute. Uses 1 Channel Divinity charge.",
                f"Creatures of your choice within 15 feet make a DC {dc} "
                "Strength saving throw.",
                _paragraphs(_feature_text(record, "Nature’s Wrath")),
                _gate_yes_no("Did a creature fail its saving throw?",
                             "Yes, it failed", "No, they all succeeded"),
                "Each creature that failed is Restrained for 1 minute (it "
                "repeats the save at the end of each of its turns).",
                pool=cd["key"] if cd else None, role="Utility")))
    if level >= 9 and cls_is("Paladin"):
        cd = _pool(pools, "Channel Divinity")
        dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
        skip.add("Abjure Foes")
        out.append(("Action", _card(
            "Abjure Foes", f"DC {dc} Wisdom save or Frightened. Up to "
            f"{max(1, mods['CHA'])} creatures. Uses 1 Channel Divinity "
            "charge.", f"Up to {max(1, mods['CHA'])} creatures within 60 ft. "
            f"make a DC {dc} Wisdom saving throw.",
            _paragraphs(_feature_text(record, "Abjure Foes")),
            _gate_yes_no("Did a creature fail its saving throw?",
                         "Yes, it failed", "No, they all succeeded"),
            "Each creature that failed is Frightened for 1 minute or until "
            "it takes damage.", pool=cd["key"] if cd else None,
            role="Utility")))
    if sub == "Oath of Vengeance" and level >= 20:
        form_card("Avenging Angel", "Avenging Angel",
                  "Spectral wings: Fly Speed 60 ft. and a Frightful Aura "
                  "for 10 minutes.",
                  ["Fly Speed 60 feet and you can hover.",
                   "Enemies starting their turn in your Aura of Protection "
                   "must succeed on a Wisdom save or be Frightened."],
                  look=("😇", "#FFF59D"))
    if sub == "Oath of Devotion" and level >= 20:
        form_card("Holy Nimbus", "Holy Nimbus",
                  f"Holy aura 10 minutes: enemies in it take "
                  f"{mods['CHA'] + sheet['prof']} Radiant at turn start.",
                  ["Advantage on saves forced by Fiends and Undead.",
                   f"Enemies that start their turn in your aura take "
                   f"{mods['CHA'] + sheet['prof']} Radiant damage.",
                   "The aura is filled with sunlight."], role="Defence",
                  look=("🌟", "#FFD54F"))
    if sub == "Oath of the Ancients" and level >= 20:
        form_card("Elder Champion", "Elder Champion",
                  "Primal aura 1 minute: regain 10 HP each turn, cast "
                  "Action spells as Bonus Actions.",
                  ["Enemies in your aura have Disadvantage on saves "
                   "against your spells and Channel Divinity.",
                   "At the start of each of your turns you regain 10 Hit "
                   "Points.",
                   "Spells with a casting time of an action can be cast as "
                   "a Bonus Action."], role="Defence",
                  look=("🌿", "#558B2F"))
    if sub == "Oath of Glory" and level >= 20:
        if form_card("Living Legend", "Living Legend",
                     "Legendary for 10 minutes: Advantage on Charisma "
                     "checks, reroll a save, turn a miss into a hit.",
                     ["Advantage on all Charisma checks.",
                      "Reaction: reroll a failed saving throw.",
                      "Once a turn, turn a missed weapon attack into a hit."],
                     look=("🏆", "#FFA000")):
            out.append(("Reaction", _card(
                "Saving Throw Reroll", "Reroll a failed saving throw and "
                "use the new roll.", "Reroll the saving throw you failed. "
                "You must use the new roll.", [], group="Reactions",
                requires_form="Living Legend", role="Defence")))
            out.append(("Action", _card(
                "Unerring Strike", "Turn one missed weapon attack into a "
                "hit.", "Once on each of your turns when you miss with a "
                "weapon attack, you can make that attack hit instead.", [],
                free=True, requires_form="Living Legend", role="Utility")))
    if cls_is("Monk"):
        die = str(class_row("Monk", level).get("Martial Arts", "1d6"))
        strike = max(mods["STR"], mods["DEX"])
        hit = strike + sheet["prof"]
        focus = _pool(pools, "Focus Points")
        dc = 8 + mods["WIS"] + sheet["prof"]
        elems = "Acid, Cold, Fire, Lightning or Thunder"

        def focus_form(feature, form, summary, notes, cost, resist=(),
                       part="Bonus Action", **extra):
            if not focus:
                return False
            ok = form_card(feature, form, summary, notes, resist=resist,
                           pool_name="Focus Points", part=part, cost=cost,
                           free=part == "Free", **extra)
            if ok:
                card = out[-1][1]
                card["summary"] = card["summary"].replace(
                    " Uses 1 Focus Points charge.",
                    f" Uses {cost} Focus Point{'s' if cost > 1 else ''}.")
                if part == "Free":
                    out[-1] = ("Bonus Action", card)
            return ok

        if sub == "Warrior of the Elements":
            notes = ["Your Unarmed Strikes have 10 feet more reach.",
                     f"Elemental Strikes: your Unarmed Strikes can deal "
                     f"{elems} damage, and a hit can force a Strength save "
                     "(push or pull 10 feet)."]
            if level >= 17:
                notes += ["Elemental Epitome: resistance to one of those "
                          "types (change it each turn).",
                          f"Empowered Strikes: once a turn, +1 {die} extra "
                          "damage with an Unarmed Strike.",
                          "Destructive Stride: Step of the Wind gives +20 ft. "
                          "Speed and damages creatures you pass."]
            if focus_form("Elemental Attunement", "Elemental Attunement",
                          "Elemental energy for 10 minutes: +10 ft. reach "
                          "and elemental Unarmed Strikes. Start of your turn.",
                          notes, 1, look=("🌀", "#26A69A")):
                out.append(("Action", _card(
                    "Elemental Strike", f"{signed(hit)} to hit, "
                    f"{plus(die, strike)} {elems}. Reach 15 ft.",
                    f"Roll a d20 and add {hit} ({signed(hit)}) for an "
                    "Unarmed Strike with 10 feet extra reach.",
                    ["On a hit you may change the damage type to Acid, "
                     "Cold, Fire, Lightning or Thunder, and force the target "
                     f"to make a DC {dc} Strength save: on a failure you "
                     "move it up to 10 feet toward or away from you."],
                    _gate("attack"),
                    f"Roll {plus(die, strike)} damage of the type you pick "
                    f"({elems}).", group="Weapon attacks",
                    requires_form="Elemental Attunement",
                    look=("🌀", "#26A69A"))))
            if level >= 6:
                skip.add("Elemental Burst")
                out.append(("Action", _card(
                    "Elemental Burst", f"DC {dc} Dexterity save, 3 x {die} "
                    f"{elems}. Uses 2 Focus Points.",
                    f"Choose a point within 120 feet and a damage type "
                    f"({elems}). Creatures in the 20-ft. Sphere make a DC "
                    f"{dc} Dexterity save.",
                    _paragraphs(_feature_text(record, "Elemental Burst")),
                    _gate("save", half=True),
                    f"Roll 3 x {die} damage of the chosen type (half on a "
                    "success).", pool=focus["key"] if focus else None,
                    cost=2)))
        if sub == "Warrior of Shadow":
            if level >= 6:
                skip.add("Shadow Step")
                out.append(("Bonus Action", _card(
                    "Shadow Step", "Teleport 60 ft. between dim light or "
                    "darkness; Advantage on your next melee attack.",
                    "You must be entirely in Dim Light or Darkness. Teleport "
                    "up to 60 feet to such a space you can see.",
                    _paragraphs(_feature_text(record, "Shadow Step")),
                    role="Utility")))
            if level >= 17:
                focus_form("Cloak of Shadows", "Cloak of Shadows",
                           "Invisible for 1 minute and Flurry of Blows is "
                           "free. Needs dim light or darkness.",
                           ["You have the Invisible condition.",
                            "You can move through occupied spaces as "
                            "Difficult Terrain.",
                            "Shadow Flurry: Flurry of Blows costs no Focus "
                            "Points."], 3, part="Action",
                           look=("🌑", "#455A64"))
        if sub == "Warrior of the Open Hand" and level >= 6:
            wp = _pool(pools, "Wholeness of Body")
            skip.add("Wholeness of Body")
            out.append(("Bonus Action", _card(
                "Wholeness of Body", f"Heal {die} + {mods['WIS']}. Uses 1 "
                "charge.", f"Roll {die} and add {mods['WIS']} (minimum 1 "
                "Hit Point regained).",
                _paragraphs(_feature_text(record, "Wholeness of Body")),
                pool=wp["key"] if wp else None, role="Defence")))
        if level >= 18:
            focus_form("Superior Defense", "Superior Defense",
                       "Resist all damage except Force for 1 minute. Start "
                       "of your turn; no action.",
                       ["You have Resistance to all damage except Force "
                        "damage."], 3,
                       resist=[k for k in DAMAGE_TYPES if k != "Force"],
                       part="Free", role="Defence", look=("💠", "#5C6BC0"))

    if sub == "Circle of the Sea":
        dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
        dice = f"{max(1, mods['WIS'])}d6"
        size = 10 if level >= 6 else 5
        notes = [f"A {size}-foot Emanation of ocean spray surrounds you for "
                 "10 minutes."]
        if level >= 6:
            notes.append("Aquatic Affinity: Swim Speed equal to your Speed.")
        resist = []
        if level >= 10:
            notes.append("Stormborn: Fly Speed equal to your Speed.")
            resist = ["Cold", "Lightning", "Thunder"]
        sea = ("🌊", "#0288D1")
        variants = [("Wrath of the Sea", "around yourself", 1)]
        if level >= 14:
            variants += [("Wrath of the Sea (an ally)",
                          "around one willing creature within 60 ft.", 1),
                         ("Wrath of the Sea (you and an ally)",
                          "around you and one willing creature within 60 "
                          "ft.", 2)]
        for name, where, cost in variants:
            if not form_card(
                    "Wrath of the Sea", name,
                    f"Ocean spray {where}: DC {dc} Constitution save or "
                    f"{dice} Cold damage.",
                    notes, resist=resist, pool_name="Wild Shape", look=sea,
                    gate=_gate("save"),
                    damage=f"On a failed save the target takes {dice} Cold "
                           "damage, and a Large or smaller creature is "
                           "pushed up to 15 feet away.", cost=cost):
                break
            card = out[-1][1]
            card["intro"] = (f"Manifest the Emanation {where}. Choose a "
                             "creature you can see in it: it makes a DC "
                             f"{dc} Constitution saving throw.")
            card["summary"] = card["summary"].replace(
                " Uses 1 Wild Shape charge.",
                f" Uses {cost} Wild Shape charge{'s' if cost > 1 else ''}.")
        out.append(("Bonus Action", _card(
            "Wrath of the Sea: Lash", f"DC {dc} Constitution save, {dice} "
            "Cold damage and a 15 ft. push.", "Choose a creature you can "
            f"see in the Emanation. It makes a DC {dc} Constitution saving "
            "throw.", ["On a failed save the target takes Cold damage "
                       f"({dice}) and, if Large or smaller, is pushed up to "
                       "15 feet away."], _gate("save"),
            f"On a failed save the target takes {dice} Cold damage.",
            requires_form="Wrath of the Sea", look=sea)))
    if sub == "Circle of the Land":
        dc = sheet["spell"]["dc"] if sheet.get("spell") else 8
        dice = f"{2 + (level >= 10) + (level >= 14)}d6"
        wild = _pool(pools, "Wild Shape")
        skip.add("Land’s Aid")
        out.append(("Action", _card(
            "Land's Aid", f"DC {dc} Constitution save: {dice} Necrotic "
            f"(half on a save), and one creature heals {dice}. Uses 1 Wild "
            "Shape charge.", f"Choose a point within 60 feet. Creatures of "
            f"your choice in the 10-ft. Sphere make a DC {dc} Constitution "
            "save.", _paragraphs(_feature_text(record, "Land’s Aid")),
            _gate("save", half=True),
            f"Roll {dice} Necrotic damage (half on a success). One "
            f"creature of your choice regains {dice} Hit Points.",
            pool=wild["key"] if wild else None)))
        if level >= 14:
            land = ("🌳", "#2E7D32")
            form_card("Nature’s Sanctuary", "Nature's Sanctuary",
                      "Spectral trees: Half Cover for you and allies, plus "
                      "your Nature's Ward resistance for allies (1 minute).",
                      ["You and your allies have Half Cover in the 15-ft. "
                       "Cube.", "Allies there gain the current Resistance "
                       "of your Nature's Ward."], pool_name="Wild Shape",
                      part="Action", look=land, role="Defence")
            out.append(("Bonus Action", _card(
                "Move the Sanctuary", "Move the Cube up to 60 ft.", "Move "
                "the Cube up to 60 feet to ground within 120 feet of you.",
                [], requires_form="Nature's Sanctuary", look=land,
                role="Defence")))
    if sub == "Trickery Domain":
        notes = ["Your illusion lasts 1 minute. You can cast spells as if "
                 "you were in its space.",
                 "Advantage on attacks against a creature within 5 ft. of "
                 "both you and the illusion that can see it."]
        if level >= 17:
            notes.append("Shared Distraction: your allies also get "
                         "Advantage against creatures within 5 ft. of the "
                         "illusion. When it ends, someone within 5 ft. "
                         f"regains {level} HP.")
        if form_card("Invoke Duplicity", "Invoke Duplicity",
                     "Create an illusion of yourself (1 minute). Advantage "
                     "when it helps you flank.", notes,
                     pool_name="Channel Divinity", look=TRICKERY):
            swap = (" You can also swap places with it."
                    if level >= 6 else "")
            out.append(("Bonus Action", _card(
                "Move the Illusion", "Move your illusion up to 30 ft."
                + swap, "Move the illusion up to 30 feet to a space you "
                "can see within 120 ft. of you." + swap, [],
                requires_form="Invoke Duplicity", role="Utility",
                look=TRICKERY)))
    if sub == "Light Domain" and level >= 17:
        form_card("Corona of Light", "Corona of Light",
                  "Sunlight aura 1 minute: enemies in the bright light have "
                  "Disadvantage on saves against your Fire and Radiant "
                  "spells.",
                  ["You emit Bright Light in 60 ft. and Dim Light 30 ft. "
                   "more.",
                   "Enemies in the Bright Light have Disadvantage on saves "
                   "against Radiance of the Dawn and Fire or Radiant "
                   "spells."], part="Action", look=CORONA)
    if sub == "College of Glamour":
        if level >= 6 and form_card(
                "Mantle of Majesty", "Mantle of Majesty",
                "Unearthly appearance for 1 minute (Concentration): cast "
                "Command as a Bonus Action for free.",
                ["You can cast Command as a Bonus Action without a spell "
                 "slot. Creatures Charmed by you automatically fail the "
                 "save."], role="Utility", look=MAJESTY):
            command = spells.get("Command")
            if command:
                part, option = spell_option(record, sheet, "Command",
                                            command)
                if option:
                    option.update(name="Command (Mantle of Majesty, free)",
                                  group="Class features", spell=None,
                                  role="Utility", look=MAJESTY,
                                  requires_form="Mantle of Majesty")
                    out.append(("Bonus Action", option))
        if level >= 14:
            form_card("Unbreakable Majesty", "Unbreakable Majesty",
                      "Majestic presence 1 minute: attackers must pass a "
                      f"DC {sheet['spell']['dc'] if sheet.get('spell') else 8}"
                      " Charisma save or miss.",
                      ["When a creature hits you with an attack roll for the "
                       "first time on a turn, it must succeed on a Charisma "
                       "save against your spell save DC or the attack "
                       "misses."], role="Defence", look=MAJESTY)


# ---------------------------------------------------------------------------
# the entry point
# ---------------------------------------------------------------------------

def class_specific(record, sheet, pools, spells):
    cls = record.get("class")
    out, skip = [], set()
    if cls == "Druid":
        _wild_shape_cards(record, sheet, pools, out, skip)
        _starry_cards(record, sheet, pools, spells, out, skip)
    elif cls == "Barbarian":
        _barbarian_cards(record, sheet, pools, out, skip)
    elif cls == "Rogue":
        _rogue_cards(record, sheet, pools, out, skip)
    elif cls == "Monk":
        _monk_cards(record, sheet, pools, out, skip)
    elif cls == "Paladin":
        _paladin_cards(record, sheet, pools, spells, out, skip)
    elif cls == "Ranger":
        _ranger_cards(record, sheet, pools, spells, out, skip)
    elif cls == "Fighter":
        _fighter_cards(record, sheet, pools, out, skip)
    elif cls == "Sorcerer":
        _sorcerer_cards(record, sheet, pools, out, skip)
    elif cls == "Warlock":
        _warlock_cards(record, sheet, pools, out, skip, spells)
    elif cls == "Wizard":
        _wizard_cards(record, sheet, pools, out, skip)
    elif cls == "Cleric":
        _cleric_cards(record, sheet, pools, out, skip)
    elif cls == "Bard":
        _bard_cards(record, sheet, pools, out, skip)
    _form_cards(record, sheet, pools, spells, out, skip)
    active = set(_effect_names(record))
    form = active_form(record) or ""
    shown = []
    for part, option in out:
        need = option.get("requires_effect")
        if need and not any(n.startswith(need) for n in active):
            continue
        need = option.get("requires_form")
        if need and not form.startswith(need):
            continue
        if option.get("form") and option["form"] == form:
            continue      # already in this form: only the change costs
        shown.append((part, option))
    return shown, skip


# ---------------------------------------------------------------------------
# riders: extra damage and reminders shown next to an attack
# ---------------------------------------------------------------------------

def _style_names(record):
    styles = record.get("class_choices", {}).get("fighting_styles", {})
    names = [v.get("feat") for v in styles.values() if isinstance(v, dict)]
    for key in ("fs1", "fs2", "fs7"):
        value = _choice(record, key)
        if isinstance(value, str):
            names.append(value)
    return [n for n in names if n]


def rider_lines(record, sheet, option):
    """Reminders for a weapon or spell attack, in plain words."""
    name = option.get("name", "")
    group = option.get("group", "")
    cls, level = record.get("class"), _level(record)
    active = _effect_names(record)
    lines = []
    weapon = group == "Weapon attacks" and name.startswith(
        ("Attack with", "Unarmed", "Psychic Blade"))
    cantrip = bool(option.get("spell")) and option["spell"]["level"] == 0
    beast_attack = bool(option.get("beast")) and group == "Weapon attacks"
    if beast_attack and cls == "Druid":
        if record.get("subclass") == "Circle of the Moon" and level >= 14:
            lines.append("Improved Lunar Radiance: once per turn, +2d10 "
                         "Radiant damage.")
    if (weapon or beast_attack) and cls == "Druid" and "Primal Strike" in str(
            _choice(record, "elemental_fury")):
        lines.append("Primal Strike: once per turn, +1d8 Cold, Fire, "
                     "Lightning or Thunder damage (choose when you hit).")
    if cantrip and cls == "Druid" and "Potent Spellcasting" in str(
            _choice(record, "elemental_fury")):
        lines.append(f"Potent Spellcasting: add +{_mods(record)['WIS']} "
                     "damage.")
    if weapon and any(n.startswith("Rage") for n in active):
        lines.append(f"Rage: +{rage_damage(level)} damage if this is a "
                     "Strength attack.")
    if weapon and "Hunter's Mark" in active:
        lines.append("Hunter's Mark: +1d6 Force damage on the marked "
                     "target.")
    if weapon and cls == "Rogue":
        lines.append(f"Sneak Attack: once per turn, +{sneak_dice(level)}d6 "
                     "if you have Advantage on the roll, or an enemy of the "
                     "target is within 5 feet of it (Finesse or Ranged "
                     "weapon).")
        if level >= 5:
            lines.append("Cunning Strike: give up Sneak Attack dice for an "
                         "effect (Poison 1d6, Trip 1d6, Withdraw 1d6).")
    if weapon and cls == "Monk" and level >= 5:
        lines.append("Stunning Strike is on the Class abilities tab.")
    if weapon and cls == "Cleric" and level >= 7 and _choice(
            record, "blessed_strikes") == "Divine Strike":
        lines.append(f"Divine Strike: once per turn, +{2 if level >= 14 else 1}"
                     "d8 Necrotic or Radiant damage.")
    if cantrip and cls == "Cleric" and level >= 7 and _choice(
            record, "blessed_strikes") == "Potent Spellcasting":
        lines.append(f"Potent Spellcasting: add +{_mods(record)['WIS']} "
                     "damage.")
    if weapon and cls == "Ranger" and record.get("subclass") == \
            "Gloom Stalker" and level >= 3:
        lines.append("Dreadful Strike: once per turn, +2d6 Psychic damage "
                     "(a number of times equal to your Wisdom modifier per "
                     "Long Rest).")
    if weapon and cls == "Ranger" and "Horde Breaker" in str(
            _choice(record, "hunters_prey")):
        lines.append("Horde Breaker: once a turn, attack a different "
                     "creature within 5 feet of the target with the same "
                     "weapon.")
    if weapon and cls == "Ranger" and level >= 3 and "Colossus Slayer" in str(
            _choice(record, "hunters_prey")):
        lines.append("Colossus Slayer: once per turn, +1d8 damage to a "
                     "target that's already missing Hit Points.")
    if weapon and cls == "Monk" and record.get("subclass") == \
            "Warrior of Mercy" and level >= 3:
        die = str(class_row("Monk", level).get("Martial Arts", "1d6"))
        lines.append(f"Hand of Harm: once per turn, +{die} + "
                     f"{_mods(record)['WIS']} Necrotic damage.")
    if weapon:
        for style in _style_names(record):
            if style == "Dueling":
                lines.append("Dueling: +2 damage with a one-handed melee "
                             "weapon and nothing in your other hand.")
            elif style == "Archery":
                lines.append("Archery: +2 to the attack roll with ranged "
                             "weapons.")
            elif style == "Great Weapon Fighting":
                lines.append("Great Weapon Fighting: with a two-handed "
                             "weapon, treat a 1 or 2 on a damage die as 3.")
    if weapon and cls == "Warlock" and "Pact of the Blade" in str(
            _choice(record, "invocations")):
        lines.append("Pact weapon: you can use Charisma for the attack and "
                     "damage rolls, and the damage can be Necrotic, "
                     "Psychic or Radiant.")
        if "Lifedrinker" in str(_choice(record, "invocations")):
            lines.append("Lifedrinker: once per turn, +1d6 Necrotic, "
                         "Psychic or Radiant, and you may spend a Hit "
                         "Die to heal.")
        if "Eldritch Smite" in str(_choice(record, "invocations")):
            lines.append("Eldritch Smite: once per turn, spend a Pact "
                         "Magic slot for +1d8 Force (+1d8 per slot level) "
                         "and knock a Huge or smaller target Prone.")
    if name == "Eldritch Blast" and cls == "Warlock":
        beams = 1 + (level >= 5) + (level >= 11) + (level >= 17)
        lines.append(f"You make {beams} beam{'s' if beams != 1 else ''}: "
                     "a separate attack roll for each.")
        invocations = _choice(record, "invocations") or []
        if any("Agonizing Blast" in str(i) for i in invocations):
            lines.append(f"Agonizing Blast: add +{_mods(record)['CHA']} "
                         "damage to each beam that hits.")
    if cls == "Wizard" and record.get("subclass") == "Evoker" and level >= 10 \
            and option.get("spell") and option["spell"].get("level", 0) >= 0 \
            and option["spell"].get("role") == "Damage":
        lines.append(f"Empowered Evocation: if this is an Evocation "
                     f"spell, add +{_mods(record)['INT']} to one damage "
                     "roll.")
    if cantrip and cls == "Wizard" and record.get("subclass") == "Evoker" \
            and level >= 3:
        lines.append(f"Potent Cantrip: if the target saves, it still "
                     "takes half damage.")
    return lines