"""Import a character from a D&D Beyond PDF (the official character sheet).

That PDF is a fillable form, so every value sits in a named field
(CharacterName, STR, Eq Name0, spellName3 ...). We read those fields and turn
them into the same kind of record the character creator saves.

No user-interface code here: read_pdf_fields() and build_record() are plain
functions, and DNDAutomate.py only has to ask for a file and show the report.

What the PDF can't tell us is listed in the report that comes back, so the
person knows what to check.
"""
import json
import re
from pathlib import Path

import equipment_data
import inventory
from character_sheet import armor_class, build_sheet
from class_engine import (CLASS_DATA, asi_levels, class_always_prepared,
                          class_feature_names, class_saves, spell_profile,
                          sub_always_prepared, subclass_names)
from class_rules import ALL_SKILLS, DECISIONS, WEAPONS

HERE = Path(__file__).resolve().parent


class ImportProblem(Exception):
    """Something the person can fix (shown as plain text)."""


def _load(name):
    try:
        return json.loads((HERE / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


SPECIES = _load("species.json")
FEATS = _load("feats.json")
BACKGROUNDS = _load("backgrounds.json")


# ---------------------------------------------------------------------------
# Reading the PDF
# ---------------------------------------------------------------------------

def read_pdf_fields(path):
    """[(page number, field name, text)] for every filled-in form field."""
    try:
        from pypdf import PdfReader  # type: ignore  # pip install pypdf
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            raise ImportProblem(
                "Reading PDFs needs a small add-on. Open a terminal and run:  "
                "pip install pypdf   then try again.")
    try:
        reader = PdfReader(str(path))
        pages = list(reader.pages)
    except Exception as err:
        raise ImportProblem(f"I couldn't open that PDF ({err}).")
    out = []
    for number, page in enumerate(pages):
        for ref in page.get("/Annots") or []:
            try:
                annot = ref.get_object()
            except Exception:
                continue
            if annot.get("/Subtype") != "/Widget":
                continue
            name, value = annot.get("/T"), annot.get("/V")
            if name is None or value in (None, "", "/Off"):
                continue
            out.append((number, str(name), str(value).strip()))
    if not any(n == "CharacterName" for _, n, _ in out):
        raise ImportProblem(
            "That doesn't look like a D&D Beyond character sheet PDF "
            "(none of its form fields were found). On D&D Beyond use "
            "'Export to PDF' on the character.")
    return out


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _num(text, default=None):
    m = re.search(r"-?\d+", str(text or ""))
    return int(m.group()) if m else default


def _match(name, options):
    """The option that matches name (any case, extra words after it ok)."""
    low = str(name).strip().lower()
    for option in options:
        if option.lower() == low:
            return option
    for option in sorted(options, key=len, reverse=True):
        if low.startswith(option.lower()):
            return option
    return None


def _feature_choices(text):
    """{feature name: [choices]} from the Features & Traits text.

    D&D Beyond writes a feature as '* Name • PHB-2024 70' and what you picked
    for it on the next line as '| Protector •'."""
    chosen, current = {}, None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("*"):
            current = re.sub(r"\s*•.*$", "", line.lstrip("* ")).strip()
            chosen.setdefault(current, [])
        elif line.startswith("|") and current:
            pick = re.sub(r"\s*•.*$", "", line.lstrip("| ")).strip()
            if pick and ":" not in pick:
                chosen[current].append(pick)
    return chosen


def _feature_names(text):
    return {re.sub(r"\s*•.*$", "", ln.strip().lstrip("* ")).strip()
            for ln in text.splitlines() if ln.strip().startswith("*")}


# ---------------------------------------------------------------------------
# Building the record
# ---------------------------------------------------------------------------

def build_record(fields):
    """(record, notes). notes = things the person should check."""
    F = {}
    for _, name, value in fields:
        F.setdefault(name.strip(), value)
    notes = []

    def get(*names):
        for n in names:
            if F.get(n):
                return F[n]
        return ""

    record = {}
    record["name"] = get("CharacterName") or "Imported Character"

    # class and level
    parts = re.findall(r"([A-Za-z]+)\s+(\d+)", get("CLASS  LEVEL", "CLASS LEVEL"))
    if not parts:
        raise ImportProblem("I couldn't read the class and level.")
    cls = _match(parts[0][0], CLASS_DATA)
    if not cls:
        raise ImportProblem(f"I don't know the class '{parts[0][0]}'.")
    level = max(1, min(20, int(parts[0][1])))
    if len(parts) > 1:
        notes.append("This sheet has more than one class. Only "
                     f"{cls} {level} was imported; the app handles one class.")
    record["class"], record["level"] = cls, level

    text = "\n".join(F[k] for k in sorted(
        (k for k in F if k.startswith("FeaturesTraits")),
        key=lambda k: _num(k, 0)) if F.get(k))
    chosen = _feature_choices(text)
    names = _feature_names(text)

    # subclass
    sub = None
    if level >= 3 or any("Subclass" in n for n in names):
        for candidate in subclass_names(cls):
            if re.search(r"\|\s*" + re.escape(candidate), text) or \
                    re.search(r"\*\s*" + re.escape(candidate), text):
                sub = candidate
                break
        if not sub:
            for candidate in subclass_names(cls):
                if candidate.lower() in text.lower():
                    sub = candidate
                    break
    if level >= 3 and not sub:
        notes.append("I couldn't tell which subclass this character has.")
    record["subclass"] = sub

    # species
    species = _match(get("RACE"), SPECIES)
    if not species:
        notes.append(f"Species '{get('RACE')}' isn't one this app knows; it "
                     "was left blank.")
    record["species"] = species or get("RACE")

    # background
    background = _match(get("BACKGROUND"), BACKGROUNDS)
    if not background:
        notes.append(f"Background '{get('BACKGROUND')}' isn't one this app "
                     "knows.")
    record["background"] = background or get("BACKGROUND")
    bg = BACKGROUNDS.get(background, {})

    # ability scores (the sheet already includes every bonus)
    scores = {}
    for abbr in ("STR", "DEX", "CON", "INT", "WIS", "CHA"):
        scores[abbr] = _num(F.get(abbr), 10)
    record["ability_scores"] = dict(scores)
    record["ability_scores_base"] = dict(scores)
    record["background_bonus"] = {}
    notes.append("Ability scores are the final numbers from the sheet. The "
                 "creator's 'base score plus background bonus' split can't "
                 "be recovered from a PDF.")

    # skills
    marks = {}
    for skill in ALL_SKILLS:
        key = skill.replace(" ", "")
        if skill == "Animal Handling":
            key = "Animal"
        mark = F.get(key + "Prof", "")
        if mark.strip():
            marks[skill] = "E" if mark.strip().upper().startswith("E") else "P"
    proficient = set(marks)
    expertise = [s for s, m in marks.items() if m == "E"]
    bg_skills = [s for s in bg.get("skills", []) if s in proficient]
    rest = [s for s in ALL_SKILLS if s in proficient and s not in bg_skills]
    info = CLASS_DATA[cls]
    options = info["skills"]["options"]
    options = list(ALL_SKILLS) if options == "any" else list(options)
    take = info["skills"]["choose"]
    class_skills = [s for s in rest if s in options][:take]
    other = [s for s in rest if s not in class_skills]
    record["background_skills"] = bg_skills
    if bg_skills != list(bg.get("skills", [])) and bg.get("skills"):
        notes.append("This character's background skills differ from the "
                     "handbook (they may have swapped one); check Skills.")

    choices = {"skills": class_skills, "other_skills": other}
    if sub:
        choices["subclass"] = sub
    record["class_choices"] = choices

    # class decisions that D&D Beyond prints as '| Choice'
    exp_specs = []
    fighting_styles = [n for n in names if FEATS.get(n, {}).get("category")
                       == "Fighting Style"]
    unfilled = []
    for spec in DECISIONS.get(cls, []):
        if spec.get("level", 1) > level:
            continue
        if spec.get("sub") and spec["sub"] != sub:
            continue
        key, kind = spec["key"], spec["type"]
        if kind == "cards" and spec.get("from_feature"):
            picks = chosen.get(spec["from_feature"], []) or chosen.get(
                spec["from_feature"].replace("’", "'"), [])
            if picks:
                choices[key] = picks[0]
            else:
                unfilled.append(spec.get("title", key))
        elif kind == "fighting_style":
            if fighting_styles:
                style = fighting_styles.pop(0)
                choices.setdefault("fighting_styles", {})[key] = {
                    "feat": style, "choices": {}, "fixed": [],
                    "abilities": [], "label": f"Fighting Style feat ({cls})"}
            else:
                unfilled.append(spec.get("title", key))
        elif kind == "weapons":
            picks = []
            for feature, got in chosen.items():
                if "Weapon Mastery" in feature:
                    for item in got:
                        picks += [p.strip() for p in item.split(",")]
            picks = [_match(p, WEAPONS) for p in picks]
            picks = [p for p in picks if p]
            if picks:
                choices[key] = picks
            else:
                unfilled.append(spec.get("title", key))
        elif kind == "expertise":
            exp_specs.append(spec)
        elif kind in ("options", "invocations", "arcanum", "tools",
                      "languages", "skills", "skill_tool", "beasts"):
            unfilled.append(spec.get("title", key))
    for spec in exp_specs:  # hand out Expertise skills in order
        count = spec.get("count", 1)
        count = count if isinstance(count, int) else 1
        choices[spec["key"]] = expertise[:count]
        expertise = expertise[count:]
    if unfilled:
        notes.append("Choices I couldn't read from the PDF, to set by hand "
                     "if you need them: " + ", ".join(dict.fromkeys(unfilled))
                     + ".")

    # things the creator works out from class data
    order = choices.get("divine_order") or choices.get("primal_order")
    profile = spell_profile(cls, sub, level, order)
    record["saving_throws"] = class_saves(cls)
    record["class_features"] = class_feature_names(cls, sub, level)
    if profile:
        record["spellcasting"] = {"ability": profile["ability"],
                                  "slots": profile["slots"],
                                  "fixed_cantrips": profile["fixed_cantrips"]}
    record["hit_die"] = info["hit_die"]
    record["proficiency_bonus"] = _num(F.get("ProfBonus"),
                                       2 + (level - 1) // 4)
    if _num(F.get("MaxHP")):
        record["max_hp"] = _num(F.get("MaxHP"))

    # species details and choices
    sdata = SPECIES.get(species, {})
    if sdata:
        picked = {}
        for choice in sdata.get("choices", []):
            opts = [o["name"] if isinstance(o, dict) else o
                    for o in choice.get("options", [])]
            for opt in opts:
                if re.search(r"\|\s*" + re.escape(opt), text):
                    picked[choice["key"]] = opt
                    break
            if choice["key"] not in picked and opts:
                notes.append(f"Species choice '{choice.get('title', choice['key'])}'"
                             " wasn't readable; set to nothing.")
        record["species_choices"] = picked
        cantrips = [e["name"] for e in sdata.get("always_cantrips", [])]
        spells = []
        speed = sdata.get("speed", 30)
        for choice in sdata.get("choices", []):
            for o in choice.get("options", []):
                if isinstance(o, dict) and o["name"] == picked.get(choice["key"]):
                    speed = o.get("speed", speed)
                    cantrips += [c for c in o.get("cantrips", [])
                                 if c not in cantrips]
                    for gained, spell in sorted(
                            o.get("spells", {}).items(),
                            key=lambda kv: int(kv[0])):
                        if int(gained) <= level:
                            spells.append(spell)
        record["species_details"] = {
            "size": str(sdata.get("size", "Medium")).split()[0],
            "speed": speed, "cantrips": cantrips, "spells": spells,
            "traits": [t["name"] if isinstance(t, dict) else t
                       for t in sdata.get("traits", [])]}

    # spells
    rows, header_level = [], 0
    for _, name, value in fields:
        m = re.match(r"spell(Header|Prepared|Name|Source)(\d+)$", name)
        if not m:
            continue
        kind, idx = m.group(1), int(m.group(2))
        if kind == "Header":
            if "CANTRIP" in value.upper():
                header_level = 0
            else:
                lv = re.search(r"(\d+)", value)
                header_level = int(lv.group(1)) if lv else header_level
            continue
        if kind == "Prepared":
            rows.append({"idx": idx, "mark": value, "level": header_level})
        else:
            if rows and rows[-1]["idx"] == idx:
                rows[-1]["name" if kind == "Name" else "source"] = value
    class_cantrips, class_spells, always, feat_spell_rows = [], [], [], []
    marked = []
    for row in rows:
        spell = re.sub(r"\s*\[R\]|\s*\*", "", row.get("name", "")).strip()
        source = row.get("source", "")
        if not spell:
            continue
        if "always prepared" in source.lower() or row["mark"] == "P":
            always.append(spell)
        elif source.lower().startswith(cls.lower()):
            if row["level"] == 0:
                class_cantrips.append(spell)
            else:
                class_spells.append(spell)
                if row["mark"] not in ("O", "", " "):
                    marked.append(spell)
        elif "(" in source:
            feat_spell_rows.append((spell, source, row["level"]))
    if profile:
        choices["cantrips"] = [c for c in class_cantrips
                               if c not in profile["fixed_cantrips"]]
        limit = profile["prepared"]
        if marked:
            choices["prepared_spells"] = marked
        elif profile["kind"] == "prepared" and 0 < len(class_spells) <= limit + 2:
            choices["prepared_spells"] = class_spells  # a short list = yours
        else:
            choices["prepared_spells"] = []
            notes.append("The PDF lists your whole class spell list without "
                         "saying which spells you have prepared, so none are "
                         "prepared yet. Pick them on the Prepare Spells tab.")
    always_calc = list(dict.fromkeys(
        class_always_prepared(cls, level)
        + sub_always_prepared(cls, sub, level, choices.get("land_type"))))
    record["always_prepared_spells"] = always_calc or always

    # feats
    background_feat = bg.get("feat")
    feat_names = []
    for n in sorted(names):
        base = re.sub(r"\s*\(.*\)$", "", n)
        if base in FEATS and base not in feat_names \
                and base != "Ability Score Improvement":
            feat_names.append(base)
    feats, feat_spells, asi = [], {}, {}
    levels = [lv for lv in asi_levels(cls) if lv <= level]
    for feat in feat_names:
        category = FEATS[feat].get("category")
        if category == "Fighting Style":
            continue
        entry_choices = {}
        if feat == background_feat:
            listed = bg.get("feat_list")
            owned = [(s, src, lv) for s, src, lv in feat_spell_rows
                     if src.lower().startswith(feat.lower())]
            if listed:
                entry_choices["list"] = listed
            if feat == "Magic Initiate":
                entry_choices["cantrips"] = [s for s, _, lv in owned if lv == 0]
                entry_choices["spell"] = [s for s, _, lv in owned if lv > 0]
                notes.append("Magic Initiate's spellcasting ability can't be "
                             "read from the PDF, so it needs your answer.")
            label = f"your {feat} ({listed}) feat" if listed else f"your {feat} feat"
            for s, _, _ in owned:
                feat_spells[s] = label
            feats.insert(0, {"source": "Background feat", "feat": feat,
                             "ability_increase": [], "choices": entry_choices})
            record["feat_slots"] = {"background": {
                "feat": feat, "choices": entry_choices,
                "fixed": ["list"] if listed else []}}
        elif category in ("General", "Epic Boon") and levels:
            lv = levels.pop(0)
            asi[str(lv)] = {"type": "feat", "feat": feat, "abilities": [],
                            "choices": {}}
            feats.append({"source": f"Level {lv} feat", "feat": feat,
                          "ability_increase": [], "choices": {}})
        else:
            feats.append({"source": "Feat", "feat": feat,
                          "ability_increase": [], "choices": {}})
    if asi:
        choices["asi"] = asi
    record["feats"] = feats
    record["feat_spells"] = feat_spells
    if background_feat and not any(f["source"] == "Background feat"
                                   for f in feats):
        notes.append(f"The {background} background normally gives "
                     f"{background_feat}, but I didn't find it on the sheet.")
    record["background_tool"] = bg.get("tool")

    # details
    record["character_details"] = {"Alignment": get("ALIGNMENT"),
                                   "Faith": get("FAITH"), "Lifestyle": ""}
    record["physical_characteristics"] = {
        "Hair": get("HAIR"), "Skin": get("SKIN"), "Eyes": get("EYES"),
        "Height": get("HEIGHT"), "Weight": get("WEIGHT"), "Age": get("AGE"),
        "Gender": get("GENDER")}
    record["personal_characteristics"] = {
        "Personality": get("PersonalityTraits"), "Ideals": get("Ideals"),
        "Bonds": get("Bonds"), "Flaws": get("Flaws")}
    other_notes = "\n".join(x for x in (
        ("Appearance: " + get("Appearance")) if get("Appearance") else "",
        get("AdditionalNotes1"), get("AdditionalNotes2")) if x)
    record["notes"] = {"Organizations": get("AlliesOrganizations"),
                       "Allies": "", "Enemies": "",
                       "Backstory": get("Backstory"), "Other": other_notes}

    # inventory
    record["inventory"], record["removed_items"] = [], []
    for _, name, value in fields:
        m = re.match(r"(Eq|Attuned|AEq)\s*Name\s*(\d+)$", name)
        if m:
            qty = _num(F.get(f"{m.group(1)} Qty{m.group(2)}")
                       or F.get(f"{m.group(1)}Qty{m.group(2)}"), 1) or 1
            inventory.add_item(record, value, max(1, qty))
    for coin in ("CP", "SP", "EP", "GP", "PP"):
        amount = _num(F.get(coin), 0)
        if amount:
            inventory.add_item(record, coin, amount, "Currency")
    record["starting_gold"] = _num(F.get("GP"), 0) or 0
    inventory.ensure_inventory(record)  # (already a list: just the flags)
    for item in record["inventory"]:
        item["equipped"] = False
    attack_names = [v for _, n, v in fields if n.startswith("Wpn Name")]
    for item in record["inventory"]:
        if item["category"] == "Weapons" and any(
                equipment_data.base_name(item["name"]) == equipment_data.base_name(a)
                or item["name"].lower() in a.lower() for a in attack_names):
            item["equipped"] = True
    if not any(i["category"] == "Weapons" and i["equipped"]
               for i in record["inventory"]):
        for item in record["inventory"]:
            if item["category"] == "Weapons":
                item["equipped"] = True
    _pick_armour(record, _num(F.get("AC")), notes)

    # Defences and saving-throw modifiers are free text on the sheet
    # ("Resistances - Fire", "Advantage on CON saving throws ..."). Keep every
    # line exactly as written; the combat defences page shows them.
    for field, key in (("Defenses", "pdf_defences"),
                       ("Defences", "pdf_defences"),
                       ("SaveModifiers", "pdf_save_modifiers"),
                       ("Save Modifiers", "pdf_save_modifiers")):
        lines = [ln.strip() for ln in (F.get(field) or "").splitlines()
                 if ln.strip()]
        if lines and key not in record:
            record[key] = lines

    # The PDF's own numbers are the truth: wherever this app would work out
    # something different (a feat, trait or magic item bonus), use the PDF's
    # number as a "set by you" value, exactly as it is on the sheet.
    try:
        sheet = build_sheet(record)
        overrides = record.setdefault("adjustments", {}).setdefault(
            "overrides", {})
        record["adjustments"].setdefault("bonuses", [])
        taken = []

        def take(target, label, pdf_value, app_value):
            if pdf_value is not None and pdf_value != app_value:
                overrides[target] = pdf_value
                taken.append(f"{label} {pdf_value}")

        take("Armor Class", "Armor Class", _num(F.get("AC")), sheet["ac"])
        take("Initiative", "Initiative", _num(F.get("Init")),
             sheet["initiative"])
        take("Speed", "Speed", _num(F.get("Speed")), sheet["speed"])
        take("Max HP", "Max HP", _num(F.get("MaxHP")), sheet["hp"])
        for ab, long_name in (("STR", "Strength"), ("DEX", "Dexterity"),
                              ("CON", "Constitution"),
                              ("INT", "Intelligence"), ("WIS", "Wisdom"),
                              ("CHA", "Charisma")):
            mine = next(a["save"] for a in sheet["abilities"]
                        if a["abbr"] == ab)
            take(f"Save {ab}", f"{long_name} save",
                 _num(F.get(f"ST {long_name}")), mine)
        for skill in sheet["skills"]:
            key = {"Animal Handling": "Animal"}.get(
                skill["name"], skill["name"].replace(" ", ""))
            take(f"Skill {skill['name']}", skill["name"], _num(F.get(key)),
                 skill["bonus"])
        for n, name in ((1, "Perception"), (2, "Insight"),
                        (3, "Investigation")):
            take(f"Passive {name}", f"Passive {name}",
                 _num(F.get(f"Passive{n}")),
                 sheet[f"passive_{name.lower()}"])
        if sheet.get("spell"):
            take("Spell Save DC", "Spell Save DC", _num(F.get("spellSaveDC0")),
                 sheet["spell"]["dc"])
            take("Spell Attack", "Spell Attack",
                 _num(F.get("spellAtkBonus0")), sheet["spell"]["attack"])
        if taken:
            notes.append(
                "These numbers differ from what this app works out (usually "
                "a feat, trait or magic item bonus), so I used the PDF's "
                "number exactly: " + "; ".join(taken) + ". They are shown "
                "as 'set by you'; change them under 'Edit stats and "
                "bonuses' on the Overview tab.")
    except Exception:
        pass
    return record, notes


def _pick_armour(record, target_ac, notes):
    """Equip the armour and Shield whose AC matches the PDF's AC."""
    armour = [i for i in record["inventory"] if i["category"] == "Armour"]
    bodies = [i for i in armour if equipment_data.kind(i["name"]) == "armor"]
    shields = [i for i in armour if equipment_data.kind(i["name"]) == "shield"]
    best = None
    for body in [None] + bodies:
        for shield in [None] + shields[:1]:
            for item in armour:
                item["equipped"] = item is body or item is shield
            try:
                ac, _ = armor_class(record)
            except Exception:
                continue
            score = (0 if ac == target_ac else 1, -(ac if target_ac is None else 0),
                     0 if body else 1, 0 if shield else 1)
            if best is None or score < best[0]:
                best = (score, body, shield)
    if best:
        for item in armour:
            item["equipped"] = item is best[1] or item is best[2]


def import_pdf(path):
    """(record, notes) from a D&D Beyond PDF file."""
    return build_record(read_pdf_fields(path))