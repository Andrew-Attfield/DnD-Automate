"""
D&D 2024 (5.5e) Beginner Helper

Start screen + step-by-step character creation.
Run with:  python DNDAutomate.py
"""

import copy
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import flet as ft

import dndbeyond_import
import equipment_data
import inventory
from class_combat import rider_lines
from effects import (BUFFS, CATALOG, DEBUFFS, apply_effects, describe,
                     label as effect_label)
from combat import (
    DAMAGE_TYPES, TAB_OF_GROUP, spell_option, TURN_PARTS, cast_variant, castable_levels, combat_options,
    ROLE_STYLE, damage_types, pool_table, rest, slot_table, tabs_for, tint,
)
from class_engine import (
    CLASS_DATA, arcanum_slots, asi_levels, class_always_prepared,
    class_capabilities, class_feature_names, class_row, class_saves, count_of,
    decisions_for, feature_cards, first_sentence, invocation_prereq,
    option_summary, recommended_spells, spell_list, spell_profile,
    sub_always_prepared, sub_info, subclass_names, weapon_pool,
    wild_shape_forms,
)
from character_sheet import (
    ABILITIES as SHEET_ABILITIES, BONUS_TARGETS, adjustments, armor_notes,
    build_sheet, class_feature_texts, headline, list_characters,
    proficiency_rows, signed,
)
from class_rules import DECISIONS as DECISIONS_ALL
from class_rules import (
    ALL_SKILLS, ARTISAN_TOOLS, EPIC_BOON_LEVEL, INVOCATION_CANTRIP_CHOICES,
    LANGUAGES, LAND_RESISTANCE, MASTERY_TEXT, MUSICAL_INSTRUMENTS,
    SUBCLASS_LEVEL, SUGGESTED_FORMS, WEAPONS, spell_heading,
)

# ---------------------------------------------------------------------------
# GAME DATA - check these against your handbook.
# ---------------------------------------------------------------------------

SPECIES = [
    "Aasimar", "Dragonborn", "Dwarf", "Elf", "Gnome",
    "Goliath", "Halfling", "Human", "Orc", "Tiefling",
]

# class name: (hit die size, one-line beginner description)
CLASSES = {
    "Barbarian": (12, "Fierce warrior who fights with Rage."),
    "Bard": (8, "Magical performer who inspires allies."),
    "Cleric": (8, "Divine spellcaster who heals and protects."),
    "Druid": (8, "Nature magic user who can shapeshift."),
    "Fighter": (10, "Master of weapons and armor."),
    "Monk": (8, "Agile martial artist."),
    "Paladin": (10, "Holy warrior with heavy armor and divine magic."),
    "Ranger": (10, "Wilderness hunter and tracker."),
    "Rogue": (8, "Sneaky expert in skills and precise strikes."),
    "Sorcerer": (6, "Innate spellcaster with raw magical power."),
    "Warlock": (8, "Spellcaster empowered by a pact with a patron."),
    "Wizard": (6, "Studied spellcaster with the widest spell choice."),
}

BACKGROUNDS = [
    "Acolyte", "Artisan", "Charlatan", "Criminal", "Entertainer", "Farmer",
    "Guard", "Guide", "Hermit", "Merchant", "Noble", "Sage",
    "Sailor", "Scribe", "Soldier", "Wayfarer",
]

ALIGNMENTS = [
    "Lawful Good", "Neutral Good", "Chaotic Good",
    "Lawful Neutral", "Neutral", "Chaotic Neutral",
    "Lawful Evil", "Neutral Evil", "Chaotic Evil",
]

LIFESTYLES = [
    "Wretched", "Squalid", "Poor", "Modest",
    "Comfortable", "Wealthy", "Aristocratic",
]

ABILITIES = [
    ("Strength", "STR"), ("Dexterity", "DEX"), ("Constitution", "CON"),
    ("Intelligence", "INT"), ("Wisdom", "WIS"), ("Charisma", "CHA"),
]

# Starting equipment (2024 rules). Each class offers a few choices, written as
# (option letter, items, gold). An empty items string means "gold only".
CLASS_EQUIPMENT = {
    "Barbarian": [
        ("A", "Greataxe, 4 Handaxes, Explorer's Pack", 15),
        ("B", "", 75),
    ],
    "Bard": [
        ("A", "Leather Armor, 2 Daggers, Musical Instrument of your choice, "
              "Entertainer's Pack", 19),
        ("B", "", 90),
    ],
    "Cleric": [
        ("A", "Chain Shirt, Shield, Mace, Holy Symbol, Priest's Pack", 7),
        ("B", "", 110),
    ],
    "Druid": [
        ("A", "Leather Armor, Shield, Sickle, Druidic Focus (Quarterstaff), "
              "Explorer's Pack, Herbalism Kit", 9),
        ("B", "", 50),
    ],
    "Fighter": [
        ("A", "Chain Mail, Greatsword, Flail, 8 Javelins, Dungeoneer's Pack", 4),
        ("B", "Studded Leather Armor, Scimitar, Shortsword, Longbow, 20 Arrows, "
              "Quiver, Dungeoneer's Pack", 11),
        ("C", "", 155),
    ],
    "Monk": [
        ("A", "Spear, 5 Daggers, Artisan's Tools or Musical Instrument chosen "
              "for the tool proficiency above, Explorer's Pack", 11),
        ("B", "", 50),
    ],
    "Paladin": [
        ("A", "Chain Mail, Shield, Longsword, 6 Javelins, Holy Symbol, "
              "Priest's Pack", 9),
        ("B", "", 150),
    ],
    "Ranger": [
        ("A", "Studded Leather Armor, Scimitar, Shortsword, Longbow, 20 Arrows, "
              "Quiver, Druidic Focus (sprig of mistletoe), Explorer's Pack", 7),
        ("B", "", 150),
    ],
    "Rogue": [
        ("A", "Leather Armor, 2 Daggers, Shortsword, Shortbow, 20 Arrows, Quiver, "
              "Thieves' Tools, Burglar's Pack", 8),
        ("B", "", 100),
    ],
    "Sorcerer": [
        ("A", "Spear, 2 Daggers, Arcane Focus (crystal), Dungeoneer's Pack", 28),
        ("B", "", 50),
    ],
    "Warlock": [
        ("A", "Leather Armor, Sickle, 2 Daggers, Arcane Focus (orb), "
              "Book (occult lore), Scholar's Pack", 15),
        ("B", "", 100),
    ],
    "Wizard": [
        ("A", "2 Daggers, Arcane Focus (Quarterstaff), Robe, Spellbook, "
              "Scholar's Pack", 5),
        ("B", "", 55),
    ],
}

# Background equipment: (items, gold). Taking gold instead gives the amount below.
BACKGROUND_EQUIPMENT = {
    "Acolyte": ("Calligrapher's Supplies, Prayer Book, Holy Symbol, "
                "Parchment (10 sheets), Robe", 8),
    "Artisan": ("Artisan's Tools (the kind from your Background), 2 Pouches, "
                "Traveler's Clothes", 32),
    "Charlatan": ("Forgery Kit, Costume, Fine Clothes", 15),
    "Criminal": ("2 Daggers, Thieves' Tools, Crowbar, 2 Pouches, "
                 "Traveler's Clothes", 16),
    "Entertainer": ("Musical Instrument, 2 Costumes, Mirror, Perfume, "
                    "Traveler's Clothes", 11),
    "Farmer": ("Sickle, Carpenter's Tools, Healer's Kit, Iron Pot, Shovel, "
               "Traveler's Clothes", 30),
    "Guard": ("Spear, Light Crossbow, 20 Bolts, Gaming Set, Hooded Lantern, "
              "Manacles, Quiver, Traveler's Clothes", 12),
    "Guide": ("Shortbow, 20 Arrows, Cartographer's Tools, Bedroll, Quiver, "
              "Tent, Traveler's Clothes", 3),
    "Hermit": ("Quarterstaff, Herbalism Kit, Bedroll, Book (philosophy), Lamp, "
               "Oil (3 flasks), Traveler's Clothes", 16),
    "Merchant": ("Navigator's Tools, 2 Pouches, Traveler's Clothes", 22),
    "Noble": ("Gaming Set, Fine Clothes, Perfume", 29),
    "Sage": ("Quarterstaff, Calligrapher's Supplies, Book (history), "
             "Parchment (8 sheets), Robe", 8),
    "Sailor": ("Dagger, Navigator's Tools, Rope, Traveler's Clothes", 20),
    "Scribe": ("Calligrapher's Supplies, Fine Clothes, Lamp, Oil (3 flasks), "
               "Parchment (12 sheets)", 23),
    "Soldier": ("Spear, Shortbow, 20 Arrows, Gaming Set, Healer's Kit, Quiver, "
                "Traveler's Clothes", 14),
    "Wayfarer": ("2 Daggers, Thieves' Tools, Gaming Set (any), Bedroll, "
                 "2 Pouches, Traveler's Clothes", 16),
}
BACKGROUND_GOLD_INSTEAD = 50

# What is inside each equipment pack (2024 rules).
PACKS = {
    "Burglar's Pack": "Backpack, Ball Bearings, Bell, 10 Candles, Crowbar, "
                      "Hooded Lantern, 7 flasks of Oil, 5 days of Rations, "
                      "Rope, Tinderbox, Waterskin",
    "Diplomat's Pack": "Chest, Fine Clothes, Ink, 5 Ink Pens, Lamp, "
                       "2 Map or Scroll Cases, 4 flasks of Oil, 5 sheets of "
                       "Paper, 5 sheets of Parchment, Perfume, Tinderbox",
    "Dungeoneer's Pack": "Backpack, Caltrops, Crowbar, 2 flasks of Oil, "
                         "10 days of Rations, Rope, Tinderbox, 10 Torches, "
                         "Waterskin",
    "Entertainer's Pack": "Backpack, Bedroll, Bell, Bullseye Lantern, "
                          "3 Costumes, Mirror, 8 flasks of Oil, 9 days of "
                          "Rations, Tinderbox, Waterskin",
    "Explorer's Pack": "Backpack, Bedroll, 2 flasks of Oil, 10 days of "
                       "Rations, Rope, Tinderbox, 10 Torches, Waterskin",
    "Priest's Pack": "Backpack, Blanket, Holy Water, Lamp, 7 days of "
                     "Rations, Robe, Tinderbox",
    "Scholar's Pack": "Backpack, Book, Ink, Ink Pen, Lamp, 10 flasks of Oil, "
                      "10 sheets of Parchment, Tinderbox",
}


def packs_in(items_text: str) -> dict:
    """Return {pack name: contents} for every pack mentioned in an item list."""
    return {name: contents for name, contents in PACKS.items()
            if name in items_text}

# Physical characteristics that must be numbers: saved name -> label shown.
# Change the units in the labels here if you prefer feet/pounds.
PHYSICAL_NUMBERS = {
    "Height": "Height (cm)",
    "Weight": "Weight (kg)",
    "Age": "Age (years)",
}

# Saved characters live in a "characters" folder next to this script. In the
# packaged .exe the program unpacks itself somewhere temporary, so saves go to
# Documents\\DnD Beginner Helper\\characters instead, where they are kept.
if getattr(sys, "frozen", False):
    SAVE_FOLDER = (Path.home() / "Documents" / "DnD Beginner Helper"
                   / "characters")
else:
    SAVE_FOLDER = Path(__file__).resolve().parent / "characters"

BEAST_BROWN = "#8D6E63"
STARRY_PURPLE = "#6A1B9A"
RAGE_RED = "#D84315"
FORM_STARTS_NEXT_TURN = False  # a new form's actions unlock on your next turn
FIELD_W = 460  # width of most input fields


def load_spells():
    """Read spells.json (next to this script). Empty dict if it's missing."""
    try:
        with open(Path(__file__).resolve().parent / "spells.json",
                  encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


SPELLS = load_spells()


def spell_role(name):
    """'Damage', 'Defence' or 'Utility' (from spells.json), or None."""
    return SPELLS.get(name, {}).get("role")


def spell_summary(name):
    """One short line: 'Level 2 Abjuration | Action | 30 feet | 8 hours'."""
    info = SPELLS.get(name)
    if not info:
        return ""
    kind = (f"{info['school']} cantrip" if info["level"] == 0
            else f"Level {info['level']} {info['school']}")
    role = info.get("role")
    parts = [f"[{role}]"] if role else []
    return " | ".join(parts + [kind, info["casting_time"], info["range"],
                               info["duration"]])


SPELL_ROLE_NAMES = ["Damage", "Defence", "Utility"]


def load_feats():
    """Read feats.json (chapter 5 feats and their choices). Empty if missing."""
    try:
        with open(Path(__file__).resolve().parent / "feats.json",
                  encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


FEATS = load_feats()


def load_backgrounds():
    """Read backgrounds.json (chapter 4). Empty if missing."""
    try:
        with open(Path(__file__).resolve().parent / "backgrounds.json",
                  encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


BACKGROUND_DATA = load_backgrounds()

# The Origin feat each background gives (2024 rules). Written from memory,
# not from your book: please check it against the Backgrounds chapter.
# Magic Initiate backgrounds also fix which spell list the feat uses.
BACKGROUND_ORIGIN_FEAT = {
    "Acolyte": ("Magic Initiate", {"list": "Cleric"}),
    "Artisan": ("Crafter", None),
    "Charlatan": ("Skilled", None),
    "Criminal": ("Alert", None),
    "Entertainer": ("Musician", None),
    "Farmer": ("Tough", None),
    "Guard": ("Alert", None),
    "Guide": ("Magic Initiate", {"list": "Druid"}),
    "Hermit": ("Healer", None),
    "Merchant": ("Lucky", None),
    "Noble": ("Skilled", None),
    "Sage": ("Magic Initiate", {"list": "Wizard"}),
    "Sailor": ("Tavern Brawler", None),
    "Scribe": ("Skilled", None),
    "Soldier": ("Savage Attacker", None),
    "Wayfarer": ("Lucky", None),
}

# Saving throws each class is proficient in (Resilient needs one you lack).
if BACKGROUND_DATA:  # the handbook text wins over the built-in copies
    BACKGROUND_ORIGIN_FEAT = {
        name: (info["feat"], {"list": info["feat_list"]}
               if info["feat_list"] else None)
        for name, info in BACKGROUND_DATA.items()}
    BACKGROUND_EQUIPMENT = {name: (info["equipment"], info["gold"])
                            for name, info in BACKGROUND_DATA.items()}
    BACKGROUND_GOLD_INSTEAD = next(iter(BACKGROUND_DATA.values()))["gold_instead"]

GAMING_SETS = ["Dice Set", "Dragonchess Set", "Playing Card Set",
               "Three-Dragon Ante Set"]

CLASS_SAVES = {name: class_saves(name) for name in CLASS_DATA}

# Classes with their own level-by-level creation screens.
BUILT_CLASSES = list(CLASS_DATA)   # every class that classes.json describes
GENERIC_CLASSES = BUILT_CLASSES


def load_species():
    """Read species.json (traits and creation choices). Empty if missing."""
    try:
        with open(Path(__file__).resolve().parent / "species.json",
                  encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


SPECIES_DATA = load_species()


def load_beasts():
    """Read beasts.json (Appendix B stat blocks). Empty dict if missing."""
    try:
        with open(Path(__file__).resolve().parent / "beasts.json",
                  encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


BEASTS = load_beasts()


def beast_cr(name):
    """A beast's challenge rating as a number (1/4 -> 0.25)."""
    text = BEASTS[name]["cr"].split()[0]
    return Fraction(text)


def beast_summary(name):
    b = BEASTS.get(name)
    if not b:
        return ""
    return (f"{b['size']} {b['type'].split(',')[0]} | CR {b['cr'].split()[0]} | "
            f"AC {b['ac']} | HP {b['hp'].split()[0]} | Speed {b['speed']}")


def eligible_beasts(max_cr, can_fly, moon_level=0):
    """Beast stat blocks a Druid may learn as Wild Shape forms.
    max_cr is a string like '1/4'. A Circle of the Moon druid can use a
    higher CR (their Druid level divided by 3, rounded down)."""
    limit = max(Fraction(max_cr), Fraction(moon_level // 3))
    return [name for name, b in BEASTS.items()
            if b["type"].startswith("Beast")
            and beast_cr(name) <= limit
            and (can_fly or "Fly" not in b["speed"])]


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def modifier(score: int) -> int:
    """Ability modifier: (score - 10) / 2, rounded down."""
    return (score - 10) // 2


def signed(n: int) -> str:
    return f"+{n}" if n >= 0 else str(n)


def read_int(field: ft.TextField, default: int, low: int, high: int) -> int:
    try:
        value = int(field.value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


def safe_filename(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in " -_").strip()
    return cleaned or "character"


def whole_number(text, low: int, high: int):
    """Return text as an int if it is digits only and in range, else None."""
    text = (text or "").strip()
    if not (text.isascii() and text.isdigit()):
        return None
    value = int(text)
    return value if low <= value <= high else None


# Newer/older Flet versions may differ; if the filter is missing we still
# check the numbers when the player presses Next.
NumbersOnly = getattr(ft, "NumbersOnlyInputFilter", None)


def number_field(label, value="", width=None, **kwargs):
    width = width or FIELD_W
    """A text box that only accepts digits and shows a number keyboard."""
    if NumbersOnly is not None:
        kwargs["input_filter"] = NumbersOnly()
    return ft.TextField(label=label, value=value, width=width,
                        keyboard_type=ft.KeyboardType.NUMBER, **kwargs)


# Flet renames some controls between versions; these keep things working.
Option = getattr(ft, "DropdownOption", None) or ft.dropdown.Option
_BaseButton = getattr(ft, "Button", None) or ft.ElevatedButton


def PrimaryButton(*args, **kwargs):
    """The app's button. If a width was given that is too narrow for the
    label, it is made wider so no text is cut off."""
    label = args[0] if args and isinstance(args[0], str) else kwargs.get("text")
    width = kwargs.get("width")
    if isinstance(label, str) and len(label) > 2 and isinstance(
            width, (int, float)):
        kwargs["width"] = max(width, 10 * len(label) + 44)
    return _BaseButton(*args, **kwargs)


def _center():
    """The 'center' alignment value (its name differs between Flet versions)."""
    for owner, name in ((getattr(ft, "alignment", None), "center"),
                        (getattr(ft, "Alignment", None), "CENTER")):
        value = getattr(owner, name, None) if owner is not None else None
        if value is not None:
            return value
    return None


CENTER = _center()


def on_pick(control, handler):
    """Attach a 'value changed' handler to a dropdown (name differs by version)."""
    for attr in ("on_select", "on_change"):
        if hasattr(control, attr):
            setattr(control, attr, handler)


# ---------------------------------------------------------------------------
# APP
# ---------------------------------------------------------------------------

def main(page: ft.Page):
    page.title = "D&D Beginner Helper"
    page.padding = 24
    page.scroll = ft.ScrollMode.AUTO
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

    data = {}                  # the character being built
    nav = {"step": 0, "saved_path": None}

    def avail_width():
        """Usable width of the window (page padding taken off)."""
        width = getattr(page, "width", None)
        if not isinstance(width, (int, float)) or width < 200:
            width = 1200
        return int(width) - 48

    def fit_cards():
        """Size the card grids to the window: 3, 2 or 1 cards across."""
        nonlocal CARD_W, LEFT_W, GRID_W, SIDE_GRID_W
        global FIELD_W
        room = avail_width()
        FIELD_W = max(240, min(460, room - 20))
        across = max(1, min(3, (room - 20 + 12) // 352))
        CARD_W = 340 if across > 1 else max(260, min(340, room - 40))
        LEFT_W = max(260, min(330, room - 40))
        GRID_W = across * CARD_W + (across - 1) * 12 + 20
        SIDE_GRID_W = max(1, min(2, across)) * CARD_W + (
            12 if across > 1 else 0) + 20

    def show(screen_builder):
        """Swap whatever is on the page for a new screen."""
        fit_cards()
        nav["screen"] = screen_builder
        nav["drawn_width"] = avail_width()
        page.controls.clear()
        # Everything is centered except the character sheet, which reads
        # from the left edge.
        page.horizontal_alignment = (
            ft.CrossAxisAlignment.START if screen_builder is sheet_screen
            else ft.CrossAxisAlignment.CENTER)
        page.add(*screen_builder())
        page.update()

    def big_button(label, on_click, width=340):
        return PrimaryButton(label, on_click=on_click, width=width, height=64)

    # ======================================================================
    # START SCREEN
    # ======================================================================

    def option_row(label, description, on_click):
        # Button with a short description beside it; wraps below on narrow screens.
        return ft.Row(
            [
                big_button(label, on_click),
                ft.Container(content=ft.Text(description), width=300),
            ],
            wrap=True,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def start_screen():
        return [
            ft.Container(height=40),
            ft.Text("D&D Beginner Helper", size=34, weight=ft.FontWeight.BOLD),
            ft.Text("Your guide to building and playing a character.",
                    italic=True),
            ft.Container(height=30),
            option_row(
                "Create a new character",
                "If you don't have a character or if you want to manually "
                "upload an existing character.",
                start_wizard,
            ),
            option_row(
                "Load an existing character",
                "If you want to load a character already in the system.",
                lambda e: show(load_screen),
            ),
            option_row(
                "Load from D&D Beyond",
                "If you want to upload an existing character from D&D Beyond.",
                lambda e: show(dndbeyond_screen),
            ),
        ]

    def placeholder(title, message):
        return [
            ft.Container(height=40),
            ft.Text(title, size=28, weight=ft.FontWeight.BOLD),
            ft.Text(message, italic=True),
            ft.Container(height=20),
            big_button("Back", lambda e: show(start_screen)),
        ]

    # ======================================================================
    # LOAD A SAVED CHARACTER AND VIEW ITS SHEET
    # The numbers come from character_sheet.py; this part only draws them.
    # ======================================================================

    SHEET_TABS = ["Overview", "Prepare Spells", "Features", "Gear", "About"]

    def load_screen():
        entries = list_characters(SAVE_FOLDER)
        out = [ft.Container(height=30),
               ft.Text("Load an existing character", size=28,
                       weight=ft.FontWeight.BOLD),
               ft.Text("Tap a character to open its sheet.", italic=True),
               ft.Container(height=10)]
        if not entries:
            out.append(ft.Text(
                f"No saved characters found in the '{SAVE_FOLDER.name}' "
                "folder yet. Create a new character and save it first.",
                width=FIELD_W))
        for path, record in entries:
            if record is None:
                out.append(ft.Card(content=ft.Container(
                    padding=14, width=FIELD_W,
                    content=ft.Column([
                        ft.Text(path.stem, size=18, weight=ft.FontWeight.BOLD),
                        ft.Text("This file couldn't be read as a character.",
                                italic=True),
                        PrimaryButton("Delete", width=160, height=44,
                                      on_click=lambda e, p=path:
                                      ask_delete(p, path.stem))]))))
                continue
            out.append(ft.Card(content=ft.Container(
                padding=14, width=FIELD_W,
                content=ft.Column([
                    ft.Text(record.get("name", path.stem), size=20,
                            weight=ft.FontWeight.BOLD),
                    ft.Text(headline(record) + (
                        f", {record['background']}"
                        if record.get("background") else "")),
                    ft.Row([
                        PrimaryButton("Open", width=160, height=44,
                                      on_click=lambda e, r=record, p=path:
                                      open_sheet(r, p)),
                        PrimaryButton("Delete", width=160, height=44,
                                      on_click=lambda e, r=record, p=path:
                                      ask_delete(p, r.get("name", p.stem)))],
                        wrap=True, spacing=10),
                ], spacing=8))))
        out += [ft.Container(height=10),
                big_button("Back", lambda e: show(start_screen))]
        return out

    def ask_delete(path, name):
        nav["delete"] = {"path": path, "name": name}
        show(delete_screen)

    def delete_screen():
        info = nav["delete"]
        note = ft.Text("", color="#E57373", width=FIELD_W)

        def confirm(e):
            try:
                Path(info["path"]).unlink()
            except OSError as err:
                note.value = f"I couldn't delete it ({err})."
                page.update()
                return
            show(load_screen)

        return [ft.Container(height=40),
                ft.Text(f"Delete {info['name']}?", size=28,
                        weight=ft.FontWeight.BOLD),
                ft.Text("This permanently removes the character's saved "
                        "file. It can't be undone.", italic=True,
                        width=FIELD_W),
                note,
                big_button("Yes, delete it", confirm, width=300),
                big_button("No, keep it", lambda e: show(load_screen),
                           width=300)]

    def open_sheet(record, path=None):
        nav["sheet"] = {"record": record, "tab": "Overview", "path": path}
        show(sheet_screen)

    def save_record():
        """Write the character file again (used to remember spell slots)."""
        path = nav["sheet"].get("path")
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps(nav["sheet"]["record"], indent=2,
                           ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass  # the screen still works, the slots just aren't remembered

    def set_sheet_tab(tab):
        nav["sheet"]["tab"] = tab
        show(sheet_screen)

    def tile(label, value, sub=None, width=120):
        # Every tile is the same height so a row of them lines up.
        lines = [ft.Text(label, size=11, weight=ft.FontWeight.BOLD),
                 ft.Text(str(value), size=22, weight=ft.FontWeight.BOLD),
                 ft.Text(sub or " ", size=11)]
        return ft.Card(content=ft.Container(
            padding=8, width=width,
            content=ft.Column(lines, spacing=0,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER)))

    def heading(text):
        return ft.Text(text, size=20, weight=ft.FontWeight.BOLD)

    GREEN = "#66BB6A"

    def ability_column(sheet):
        cards = []
        for a in sheet["abilities"]:
            cards.append(ft.Card(content=ft.Container(
                padding=8, width=130,
                content=ft.Column([
                    ft.Text(a["name"].upper(), size=11,
                            weight=ft.FontWeight.BOLD),
                    ft.Text(f"{a['score']}  ({signed(a['mod'])})", size=22,
                            weight=ft.FontWeight.BOLD),
                ], spacing=0,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER))))
        return ft.Column(cards, spacing=0)

    def skill_column(sheet):
        rows = [ft.Text("Skills", size=18, weight=ft.FontWeight.BOLD),
                ft.Text("Green = trained, bold green = Expertise",
                        italic=True, size=11)]
        for skill in sheet["skills"]:
            trained = skill["level"] > 0
            color = GREEN if trained else None
            weight = (ft.FontWeight.BOLD if skill["level"] == 2
                      else ft.FontWeight.W_500 if trained else None)
            rows.append(ft.Row([
                ft.Text(["\u25cb", "\u25cf", "\u25cf\u25cf"][skill["level"]],
                        width=22, size=12, color=color),
                ft.Text(skill["name"], width=125, size=14, weight=weight,
                        color=color),
                ft.Text(skill["ability"], width=34, size=11, color=color),
                ft.Text(signed(skill["bonus"]), width=30, size=14,
                        weight=weight, color=color),
                ft.Text(skill["source"], size=10, italic=True, color=color),
            ], spacing=2))
        return ft.Card(content=ft.Container(
            ft.Column(rows, spacing=2), width=380, padding=10))

    def box(title, rows, width=330):
        """A titled card. rows are controls."""
        return ft.Card(content=ft.Container(
            padding=10, width=width,
            content=ft.Column(
                [ft.Text(title, size=18, weight=ft.FontWeight.BOLD)] + rows,
                spacing=3)))

    def darkvision(rec):
        trait = next((t for t in SPECIES_DATA.get(rec.get("species"), {})
                      .get("traits", []) if t["name"] == "Darkvision"), None)
        if not trait or "Darkvision" not in rec.get("species_details", {}).get(
                "traits", []):
            return None
        match = re.search(r"range of (\d+) feet", " ".join(trait["text"]))
        return f"{match.group(1)} ft." if match else "yes"

    def senses_box(rec, sheet):
        rows = []
        for label, key in (("Passive Perception", "passive_perception"),
                           ("Passive Insight", "passive_insight"),
                           ("Passive Investigation", "passive_investigation")):
            rows.append(ft.Row([ft.Text(str(sheet.get(key, "-")), width=36,
                                        size=16, weight=ft.FontWeight.BOLD),
                                ft.Text(label, size=14)], spacing=6))
        dark = darkvision(rec)
        if dark:
            rows.append(ft.Row([ft.Text(dark, width=36, size=12,
                                        weight=ft.FontWeight.BOLD),
                                ft.Text("Darkvision", size=14)], spacing=6))
        return box("Senses", rows)

    def saves_box(sheet, eff=None):
        rows = []
        marks = {"adv": ("Advantage", GREEN), "dis": ("Disadvantage", "#E53935"),
                 "fail": ("Auto-fail", "#E53935"),
                 "cancel": ("Adv + Dis: normal", None)}
        if eff and eff["save_dice"]:
            rows.append(ft.Text("Add " + ", ".join(eff["save_dice"]),
                                size=12, italic=True, width=300))
        for a in sheet["abilities"]:
            color = GREEN if a["save_prof"] else None
            state = (eff or {}).get("saves", {}).get(a["abbr"])
            row = [
                ft.Text("\u25cf" if a["save_prof"] else "\u25cb", width=22,
                        size=12, color=color),
                ft.Text(a["name"], width=110, size=14, color=color,
                        weight=ft.FontWeight.W_500 if a["save_prof"] else None),
                ft.Text(signed(a["save"]), width=34, size=14, color=color,
                        weight=ft.FontWeight.W_500 if a["save_prof"] else None)]
            if state:
                word, shade = marks[state]
                row.append(ft.Text(word, size=12, color=shade))
            rows.append(ft.Row(row, spacing=2))
        return box("Saving Throws", rows)

    def training_box(rec):
        rows = proficiency_rows(rec)
        controls = [ft.Text(f"{label}: {text}", size=13, width=300)
                    for label, text in rows]
        return box("Proficiencies & Training", controls or [
            ft.Text("None recorded.", italic=True, size=13)])

    def spell_tiles(sheet):
        """Spell save DC and spell attack (empty for non-casters)."""
        info = sheet.get("spell")
        if not info:
            return []
        mod = info["mod"]
        return [tile("SPELL SAVE DC", info["dc"], f"{info['ability']} spells"),
                tile("SPELL ATTACK", signed(info["attack"]),
                     f"{info['ability']} mod {signed(mod)}")]

    def home_rest(kind):
        rec = nav["sheet"]["record"]
        rest(rec, build_sheet(rec), kind)
        if kind == "long":                 # a long rest also heals fully
            rec["hp_current"] = build_sheet(rec)["hp"]
            rec["hp_temp"] = 0
            rec["death_saves"] = {"success": 0, "fail": 0}
        save_record()
        show(sheet_screen)

    def home_toggle_slot(level, index):
        used = slots_used_of(level)
        set_slots_used(level, used + 1 if index >= used else used - 1)
        show(sheet_screen)

    def home_slots_card(rec):
        rows = []
        for level, total, used in slot_table(rec):
            circles = [ft.Container(
                width=28, height=28, border_radius=14, ink=True,
                bgcolor=COMBAT_USED if i < used else COMBAT_FREE,
                on_click=lambda e, lv=level, i=i: home_toggle_slot(lv, i))
                for i in range(total)]
            rows.append(ft.Row([
                ft.Text(f"Level {level}", width=64, weight=ft.FontWeight.W_500),
                ft.Row(circles, spacing=5),
                ft.Text(f"{total - used} of {total}", size=12)],
                spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        title = "Spell slots" if rows else "Rest"
        if not rows:
            rows.append(ft.Text("No spell slots.", italic=True, size=13))
        return ft.Card(content=ft.Container(
            padding=10, width=330, content=ft.Column([
                ft.Text(title, size=18, weight=ft.FontWeight.BOLD),
                ft.Text("A red circle is a used slot. Tap one to spend or "
                        "restore it.", size=11, italic=True), *rows,
                ft.Row([ft.TextButton("Short rest",
                                      on_click=lambda e: home_rest("short")),
                        ft.TextButton("Long rest",
                                      on_click=lambda e: home_rest("long"))])],
                spacing=4)))

    def tab_overview(rec, sheet):
        mx = sheet["hp"]
        cur = min(int(rec.get("hp_current", mx)), mx)
        temp = int(rec.get("hp_temp", 0))
        form = rec.get("form")
        form_row = []
        if form and not form.get("pending"):
            lines = form_effect_lines(rec, form)
            form_row = [ft.Container(
                content=ft.Column([
                    ft.Text("CURRENT FORM", size=11,
                            weight=ft.FontWeight.BOLD),
                    ft.Text(("🐾 " if form["name"].startswith("Wild Shape:")
                             else "") + form["name"], size=20,
                            weight=ft.FontWeight.BOLD),
                    *[ft.Text(line, size=13, width=FIELD_W - 40)
                      for line in lines
                      if form["name"].startswith("Wild Shape:")]],
                    spacing=4),
                padding=12, border_radius=10, width=FIELD_W,
                bgcolor=tint(BEAST_BROWN) if form["name"].startswith(
                    "Wild Shape:") else "#2B2B2B")]
        return [
            *form_row,
            PrimaryButton("Edit stats and bonuses", width=260, height=40,
                          on_click=lambda e: show(stats_screen)),
            ft.Row([
                tile("ARMOR CLASS", sheet["ac"], "estimate"),
                tile("SPEED", f"{sheet['speed']} ft."),
                tile("INITIATIVE", signed(sheet["initiative"])),
                tile("PROFICIENCY", signed(sheet["prof"])),
                *spell_tiles(sheet),
                tile("HIT POINTS", f"{cur} / {mx}",
                     f"+{temp} temp" if temp else sheet.get("hp_note",
                                                            "average"),
                     width=150)],
                wrap=True, spacing=0, run_spacing=0,
                alignment=ft.MainAxisAlignment.START),
            ft.Text(f"Armor Class is worked out from your starting equipment "
                    f"({sheet['ac_note']}). Magic items and later purchases "
                    "aren't counted.", italic=True, size=12, width=FIELD_W),
            ft.Container(height=10),
            ft.Row([ability_column(sheet), skill_column(sheet),
                    ft.Column([senses_box(rec, sheet), saves_box(sheet),
                               training_box(rec), home_slots_card(rec)],
                              spacing=0)],
                   wrap=True, spacing=20,
                   vertical_alignment=ft.CrossAxisAlignment.START,
                   alignment=ft.MainAxisAlignment.START),
        ]

    def spell_card_data(rec, sheet, name):
        """An option-like dict for a spell (summary, detail, damage), the same
        as the combat screens use, even for spells you can't cast in combat."""
        info = SPELLS[name]
        _part, option = spell_option(rec, sheet, name, info)
        if option:
            return option
        kind = ("cantrip" if info["level"] == 0
                else f"level {info['level']}")
        return {"name": name, "group": "Spells",
                "summary": f"{info['school']} {kind}, {info['casting_time']}",
                "damage": None,
                "detail": [f"{info['school']} {kind}. Range {info['range']}. "
                           f"Components {info['components']}. Duration "
                           f"{info['duration']}."] + list(info["text"]),
                "spell": {"role": info.get("role", "")}}

    def prepare_pool(rec, prof):
        """{spell level: [names]} you could prepare (not counting spells you
        always have prepared)."""
        always = set(rec.get("always_prepared_spells", []))
        picked = rec.get("class_choices", {})
        pool = {}
        for spell_level in range(1, prof["max_level"] + 1):
            if prof["kind"] == "wizard":
                names = [n for n in picked.get("spellbook", [])
                         if n in spell_list("Wizard", spell_level)]
            else:
                lists = [prof["list_class"]]
                if rec.get("class") == "Bard" and rec.get("level", 1) >= 10:
                    lists += ["Cleric", "Druid", "Wizard"]  # Magical Secrets
                names = sorted({n for lc in lists
                                for n in spell_list(lc, spell_level)})
            names = [n for n in names if n not in always]
            if names:
                pool[spell_level] = names
        return pool

    def tab_spells(rec, sheet):
        info = sheet.get("spell")
        if not info:
            return [ft.Text("This character can't cast spells.", italic=True)]
        picked = rec.setdefault("class_choices", {})
        choices = rec.get("class_choices", {})
        prof = spell_profile(rec.get("class"), rec.get("subclass"),
                             rec.get("level", 1),
                             choices.get("divine_order")
                             or choices.get("primal_order"))
        out = [ft.Row([
            tile("SPELL ABILITY", info["ability"]),
            tile("SPELL SAVE DC", info["dc"]),
            tile("SPELL ATTACK", signed(info["attack"])),
        ], wrap=True, alignment=ft.MainAxisAlignment.START)]
        out.append(home_slots_card(rec))
        species = rec.get("species_details", {})
        always = rec.get("always_prepared_spells", [])
        shown = set()

        def group(title, names, note=""):
            names = [n for n in dict.fromkeys(names) if n not in shown]
            if not names:
                return
            shown.update(names)
            out.append(heading(title))
            if note:
                out.append(ft.Text(note, italic=True, size=12, width=FIELD_W))
            for name in names:
                out.append(with_details(
                    ft.Text(name, weight=ft.FontWeight.W_500), spell_info(name)))

        if prof and prof["prepared"]:
            limit = prof["prepared"]
            pool = prepare_pool(rec, prof)
            allowed = {n for names in pool.values() for n in names}
            have = [n for n in picked.get("prepared_spells", [])
                    if n in allowed]
            counter = ft.Text(f"Prepared: {len(have)} of {limit}", size=18,
                              weight=ft.FontWeight.BOLD)
            message = ft.Text("", size=13, color="#E53935", width=FIELD_W)
            role_now = nav["sheet"].get("role", "All")

            def refresh_counter():
                n = len(have)
                counter.value = f"Prepared: {n} of {limit}"
                counter.color = ("#E53935" if n > limit else GREEN
                                 if n == limit else None)

            def toggled(name, box):
                if box.value:
                    if len(have) >= limit:
                        box.value = False
                        message.value = (f"You can only prepare {limit} "
                                         "spells. Un-tick one first.")
                        page.update()
                        return
                    have.append(name)
                elif name in have:
                    have.remove(name)
                message.value = ""
                picked["prepared_spells"] = list(have)
                save_record()
                refresh_counter()
                page.update()

            def set_role(role):
                nav["sheet"]["role"] = role
                show(sheet_screen)

            def spell_card(name, locked):
                data = spell_card_data(rec, sheet, name)
                colours, symbols, kinds = card_style(data)
                label = f"{name}" + (f"  [{data['spell']['role']}]"
                                     if data["spell"]["role"] else "")
                if locked:
                    box = ft.Checkbox(label=label, value=True, disabled=True)
                else:
                    box = ft.Checkbox(label=label, value=name in have)
                    box.on_change = lambda e, n=name, b=box: toggled(n, b)
                title = [box]
                if symbols:
                    title.append(ft.Text(symbols, size=18,
                                         tooltip=", ".join(kinds)))
                return framed_card(colours, [
                    with_details(
                        ft.Row(title, spacing=4, wrap=True),
                        (data["summary"] + ("  Always prepared." if locked
                                            else ""),
                         lambda d=data: [ft.Text(line, width=CARD_W - 40)
                                         for line in d["detail"]]),
                        CARD_W)])

            where = ("your spellbook" if prof["kind"] == "wizard"
                     else f"the {prof['list_class']} spell list")
            def unprepare_all(e=None):
                have.clear()
                picked["prepared_spells"] = []
                save_record()
                show(sheet_screen)

            out += [ft.Container(height=6),
                    ft.Container(width=GRID_W, content=ft.Row([
                        ft.Row([heading("Prepare your spells"), counter],
                               spacing=20,
                               vertical_alignment=ft.CrossAxisAlignment.END),
                        PrimaryButton("Unprepare all", width=170, height=40,
                                      on_click=unprepare_all)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER)),
                    ft.Text(f"Tick the spells you want ready, from {where}, "
                            f"up to level {prof['max_level']}. You can change "
                            "them after a Long Rest. Cantrips and spells you "
                            "always have prepared don't count.", italic=True,
                            size=12, width=FIELD_W), message,
                    ft.Row([PrimaryButton(r, width=130, height=40,
                                          disabled=(r == role_now),
                                          on_click=lambda e, r=r: set_role(r))
                            for r in ("All", "Prepared", "Damage", "Utility",
                                      "Defence")],
                           wrap=True, spacing=8, run_spacing=6)]
            for spell_level in sorted(set(pool) | {
                    SPELLS.get(a, {}).get("level") for a in always
                    if SPELLS.get(a, {}).get("level")}):
                names = sorted(set(pool.get(spell_level, []))
                               | {a for a in always
                                  if SPELLS.get(a, {}).get("level")
                                  == spell_level})

                def wanted(n):
                    role = SPELLS.get(n, {}).get("role")
                    if role_now == "Prepared":
                        return n in have or n in always
                    return role_now == "All" or role == role_now

                names = [n for n in names if wanted(n)]
                if not names:
                    continue
                out.append(ft.Container(height=6))
                out.append(section_banner(
                    f"Level {spell_level}",
                    f"{sum(1 for n in names if n in have)} prepared",
                    GRID_W - 20))
                out.append(card_grid([spell_card(n, n in always)
                                      for n in names]))
            shown.update(allowed | set(always))
        else:
            group("Prepared spells", picked.get("prepared_spells", []))
            group("Always prepared", always,
                  "These don't count against your prepared spells.")
        fixed = rec["spellcasting"].get("fixed_cantrips", [])
        group("Cantrips", fixed + picked.get("cantrips", []))
        group("Mystic Arcanum", list(picked.get("arcanum", {}).values()))
        extra = list(species.get("cantrips", [])) + list(species.get("spells", []))
        extra += list(rec.get("feat_spells", {}))
        group("From your species and feats", extra)
        return out

    def set_feature_view(view):
        nav["sheet"]["feature_view"] = view
        show(sheet_screen)

    def tab_features(rec, sheet):
        FEATURE_W = max(300, min(500, avail_width() - 8))
        species = rec.get("species") or "Race"
        entries = {"Class features": [], f"{species} features": [],
                   "Feats": []}
        class_key, race_key, feat_key = list(entries)

        for level, name, text in class_feature_texts(rec):
            paras = [p for p in text.split("\n\n") if p]
            summary = first_sentence(paras[0], 120) if paras else ""
            entries[class_key].append(ft.Column([with_details(
                ft.Text(f"Level {level} - {name}", weight=ft.FontWeight.W_500,
                        width=FEATURE_W - 120),
                (summary, lambda ps=paras: [
                    ft.Text(p, width=FIELD_W - 30) for p in ps]))],
                spacing=2))
        facts = SPECIES_DATA.get(rec.get("species"), {})
        have = set(rec.get("species_details", {}).get("traits", []))
        for trait in [t for t in facts.get("traits", [])
                      if t["name"] in have]:
            entries[race_key].append(ft.Column([with_details(
                ft.Text(trait["name"], weight=ft.FontWeight.W_500,
                        width=FEATURE_W - 120),
                trait_info(trait))], spacing=2))
        for entry in [f for f in rec.get("feats", []) if f.get("feat")]:
            col = feat_block(entry["feat"], FEATURE_W - 120)
            bits = []
            if entry.get("ability_increase"):
                bits.append("+1 " + ", ".join(entry["ability_increase"]))
            for key, value in entry.get("choices", {}).items():
                if isinstance(value, dict):
                    value = ", ".join(value.get("skills", [])
                                      + value.get("tools", []))
                elif isinstance(value, list):
                    value = ", ".join(value)
                bits.append(f"{key.replace('_', ' ')}: {value}")
            line = f"{entry.get('source', '')}" + (
                f" - {'; '.join(bits)}" if bits else "")
            if line.strip(" -"):
                col.append(ft.Text(line, size=12, italic=True,
                                   width=FIELD_W))
            entries[feat_key].append(ft.Column(col, spacing=2))

        views = ["All"] + [k for k, v in entries.items() if v]
        view = nav["sheet"].get("feature_view", "All")
        if view not in views:
            view = "All"
        buttons = ft.Row([PrimaryButton(v, width=max(190, 11 * len(v) + 60),
                                        height=40,
                                        disabled=(v == view),
                                        on_click=lambda e, v=v:
                                        set_feature_view(v))
                          for v in views],
                         wrap=True, spacing=8, run_spacing=6)
        out = [buttons, ft.Container(height=6)]
        shown = [k for k, v in entries.items()
                 if v and (view == "All" or view == k)]
        if not shown:
            return out + [ft.Text("No features to show yet.", italic=True)]

        def box(title, rows):
            return ft.Card(content=ft.Container(
                padding=10, width=FEATURE_W,
                content=ft.Column(
                    [ft.Text(f"{title} ({len(rows)})", size=18,
                             weight=ft.FontWeight.BOLD)] + rows, spacing=8)))

        if view == "All":
            # one box per kind of feature, side by side
            out.append(ft.Row([box(k, entries[k]) for k in shown], wrap=True,
                              spacing=12, run_spacing=12,
                              vertical_alignment=ft.CrossAxisAlignment.START))
        else:
            # one kind: every feature gets its own card, filling the width
            key = shown[0]
            out.append(ft.Text(f"{key} ({len(entries[key])})", size=18,
                               weight=ft.FontWeight.BOLD))
            out.append(ft.Row(
                [ft.Card(content=ft.Container(padding=10, width=FEATURE_W,
                                              content=row))
                 for row in entries[key]],
                wrap=True, spacing=12, run_spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START))
        return out

    # ---- Edit stats / My bonuses ----
    def parse_signed(text):
        try:
            return int(str(text).strip().replace("+", "", 1))
        except (TypeError, ValueError):
            return None

    def stats_changed():
        save_record()
        show(stats_screen)

    def stat_row(label, value, mark, on_edit):
        return ft.Row([
            ft.Text(label, size=14, width=150),
            ft.Text(str(value), size=15, weight=ft.FontWeight.BOLD, width=44),
            ft.Text(mark, size=11, italic=True, width=70),
            PrimaryButton("Edit", on_click=on_edit, width=80, height=34)],
            spacing=4)

    def stats_screen():
        rec = nav["sheet"]["record"]
        sheet = build_sheet(rec)
        info = sheet["adjust_info"]
        adj = adjustments(rec)
        box_w = max(300, min(380, avail_width() - 8))

        def edit(kind, target):
            def go(e):
                nav["stat"] = {"kind": kind, "target": target}
                show(stat_edit_screen)
            return go

        def mark(target):
            i = info.get(target, {})
            if i.get("override") is not None:
                return "set by you"
            return f"{i['bonus']:+d} bonus" if i.get("bonus") else ""

        def card(title, rows):
            return ft.Card(content=ft.Container(
                padding=10, width=box_w,
                content=ft.Column([ft.Text(title, size=18,
                                           weight=ft.FontWeight.BOLD)] + rows,
                                  spacing=4)))

        boxes = []
        boxes.append(card("Ability scores", [
            stat_row(name, sheet["abilities"][i]["score"], "",
                     edit("ability", abbr))
            for i, (abbr, name) in enumerate(SHEET_ABILITIES)]))
        combat = [("Armor Class", sheet["ac"]),
                  ("Initiative", signed(sheet["initiative"])),
                  ("Speed", sheet["speed"]), ("Max HP", sheet["hp"]),
                  ("Proficiency Bonus", signed(sheet["prof"]))]
        if sheet.get("spell"):
            combat += [("Spell Save DC", sheet["spell"]["dc"]),
                       ("Spell Attack", signed(sheet["spell"]["attack"]))]
        boxes.append(card("Combat numbers", [
            stat_row(t, v, mark(t), edit("adjust", t)) for t, v in combat]))
        boxes.append(card("Saving throws", [
            stat_row(f"{n} save", signed(a["save"]), mark(f"Save {a['abbr']}"),
                     edit("adjust", f"Save {a['abbr']}"))
            for a, (_, n) in zip(sheet["abilities"], SHEET_ABILITIES)]))
        boxes.append(card("Skills", [
            stat_row(k["name"], signed(k["bonus"]), mark(f"Skill {k['name']}"),
                     edit("adjust", f"Skill {k['name']}"))
            for k in sheet["skills"]]))
        boxes.append(card("Passive senses", [
            stat_row(lbl, sheet[key], mark(lbl), edit("adjust", lbl))
            for lbl, key in (("Passive Perception", "passive_perception"),
                             ("Passive Insight", "passive_insight"),
                             ("Passive Investigation",
                              "passive_investigation"))]))

        def remove_bonus(i):
            def go(e):
                adj["bonuses"].pop(i)
                stats_changed()
            return go

        bonus_rows = [ft.Text("Bonuses that apply on top of the calculated "
                              "numbers: from feats, traits, magic items, "
                              "anything the sheet doesn't work out itself.",
                              size=12, italic=True, width=box_w - 30)]
        if not adj["bonuses"]:
            bonus_rows.append(ft.Text("No bonuses yet.", italic=True))
        for i, b in enumerate(adj["bonuses"]):
            bonus_rows.append(ft.Row([
                ft.Text(f"{b['amount']:+d} {b['target']}"
                        + (f" ({b['note']})" if b.get("note") else ""),
                        size=14, width=box_w - 130),
                PrimaryButton("Remove", on_click=remove_bonus(i), width=110,
                              height=34)], spacing=4))
        bonus_rows.append(PrimaryButton(
            "Add a bonus", width=200, height=40,
            on_click=lambda e: show(bonus_add_screen)))
        boxes.insert(0, card("My bonuses", bonus_rows))
        return [ft.Container(height=20),
                ft.Text("Edit stats and bonuses", size=26,
                        weight=ft.FontWeight.BOLD),
                ft.Text("Fix any number that was read wrong from a PDF or "
                        "that the app can't work out. Ability scores change "
                        "the character itself. Other numbers can be set "
                        "exactly, and a set number stays until you reset it.",
                        italic=True, width=min(FIELD_W + 200,
                                               avail_width() - 8)),
                big_button("Done", lambda e: show(sheet_screen), width=200),
                ft.Row(boxes, wrap=True, spacing=12, run_spacing=12,
                       vertical_alignment=ft.CrossAxisAlignment.START),
                big_button("Done", lambda e: show(sheet_screen), width=200)]

    def stat_edit_screen():
        rec = nav["sheet"]["record"]
        what = nav["stat"]
        sheet = build_sheet(rec)
        target = what["target"]
        note = ft.Text("", color="#E57373", width=FIELD_W)
        if what["kind"] == "ability":
            current = rec["ability_scores"].get(target, 10)
            field = number_field("New score (1 to 30)", str(current),
                                 width=200)
            heading_text = f"{dict(SHEET_ABILITIES)[target]} score"

            def save(e):
                value = parse_signed(field.value)
                if value is None or not 1 <= value <= 30:
                    note.value = "Enter a whole number from 1 to 30."
                    page.update()
                    return
                rec["ability_scores"][target] = value
                stats_changed()

            return [ft.Container(height=30),
                    ft.Text(heading_text, size=26, weight=ft.FontWeight.BOLD),
                    ft.Text("This changes the character's score, so "
                            "everything worked out from it follows.",
                            italic=True, width=FIELD_W),
                    field, note,
                    big_button("Save", save, width=240),
                    big_button("Cancel", lambda e: show(stats_screen),
                               width=240)]
        info = sheet["adjust_info"].get(target)
        if info is None:   # a passive score (no bonus list), still editable
            info = {"calculated": "", "bonus": 0,
                    "override": adjustments(rec)["overrides"].get(target)}
        shown = info["override"] if info["override"] is not None \
            else info["calculated"]
        field = ft.TextField(label="Set it to", width=200,
                             value=str(shown))

        def save(e):
            value = parse_signed(field.value)
            if value is None:
                note.value = "Enter a whole number (a minus sign is fine)."
                page.update()
                return
            adjustments(rec)["overrides"][target] = value
            stats_changed()

        def reset(e):
            adjustments(rec)["overrides"].pop(target, None)
            stats_changed()

        lines = [f"Worked out by the app: {info['calculated']}"
                 + (f" (includes {info['bonus']:+d} from your bonuses)"
                    if info["bonus"] else "")]
        if info["override"] is not None:
            lines.append(f"You have set it to {info['override']}.")
        return [ft.Container(height=30),
                ft.Text(target, size=26, weight=ft.FontWeight.BOLD)] + [
            ft.Text(t, width=FIELD_W) for t in lines] + [
            field, note,
            big_button("Save", save, width=240),
            big_button("Reset to worked-out number", reset, width=300),
            big_button("Cancel", lambda e: show(stats_screen), width=240)]

    def bonus_add_screen():
        rec = nav["sheet"]["record"]
        target_f = make_dropdown("What it applies to", BONUS_TARGETS,
                                 "Armor Class")
        amount_f = ft.TextField(label="Amount (for example 1 or -2)",
                                width=200, value="1")
        note_f = ft.TextField(label="Where it comes from (optional)",
                              width=FIELD_W)
        note = ft.Text("", color="#E57373", width=FIELD_W)

        def save(e):
            amount = parse_signed(amount_f.value)
            if not target_f.value:
                note.value = "Choose what it applies to."
            elif not amount:
                note.value = "Enter a whole number that isn't zero."
            else:
                adjustments(rec)["bonuses"].append({
                    "target": target_f.value, "amount": amount,
                    "note": (note_f.value or "").strip()})
                stats_changed()
                return
            page.update()

        return [ft.Container(height=30),
                ft.Text("Add a bonus", size=26, weight=ft.FontWeight.BOLD),
                ft.Text("It is added to the number the app works out. For "
                        "example +1 Armor Class from the Defense fighting "
                        "style, or +5 Initiative from Alert.", italic=True,
                        width=FIELD_W),
                target_f, amount_f, note_f, note,
                big_button("Add bonus", save, width=240),
                big_button("Cancel", lambda e: show(stats_screen),
                           width=240)]

    # ---- Inventory ----
    def inv_changed(back=None):
        save_record()
        show(back or sheet_screen)

    ITEM_W = 340

    def item_notes(rec, item):
        """Short stat lines for a weapon or armour card."""
        what = equipment_data.kind(item["name"])
        lines = []
        if what == "weapon":
            info = equipment_data.weapon(item["name"])
            lines.append(f"{info['category']} {info['melee_ranged'].lower()}"
                         f" | {info['damage']}")
            lines.append(f"{info['properties'] or 'No properties'}"
                         f" | Mastery: {info['mastery']}")
            base = equipment_data.base_name(item["name"])
            if base in WEAPONS:
                from combat import _proficient
                lines.append("Proficient: add your Proficiency Bonus"
                             if _proficient(rec, base) else
                             "Not proficient: no Proficiency Bonus to attack")
        elif what in ("armor", "shield"):
            info = equipment_data.armor(item["name"])
            lines.append(f"{equipment_data.armor_ac_text(item['name'])}"
                         + (f" | {info['category']} armor"
                            if what == "armor" else ""))
            lines.extend(armor_notes(rec, item["name"]))
        return lines

    def item_row(rec, item):
        def bump(delta, item=item):
            def go(e):
                inventory.set_quantity(rec, item["name"],
                                       item["qty"] + delta)
                inv_changed()
            return go

        def remove(e, item=item):
            inventory.remove_item(rec, item["name"])
            inv_changed()

        def toggle(e, item=item):
            if item.get("equipped"):
                inventory.unequip(rec, item["name"])
            else:
                inventory.equip(rec, item["name"])
            inv_changed()

        lines = [ft.Text(item["name"], size=15, weight=ft.FontWeight.BOLD)]
        lines += [ft.Text(t, size=11, italic=True, width=ITEM_W - 70)
                  for t in item_notes(rec, item)]
        lines += [ft.Row([PrimaryButton("-", on_click=bump(-1), width=44,
                                       height=34),
                         ft.Text(str(item["qty"]), size=17,
                                 weight=ft.FontWeight.BOLD,
                                 text_align=ft.TextAlign.CENTER, width=34),
                         PrimaryButton("+", on_click=bump(1), width=44,
                                       height=34),
                         PrimaryButton("Remove", on_click=remove,
                                       width=120, height=34)],
                        spacing=4)]
        if inventory.equipable(item):
            lines.append(PrimaryButton(
                "Unequip" if item.get("equipped") else "Equip",
                on_click=toggle, width=120, height=34))
        return ft.Card(content=ft.Container(
            padding=8, width=ITEM_W,
            content=ft.Row([
                ft.Text(inventory.icon_for(item["name"], item["category"]),
                        size=28),
                ft.Column(lines, spacing=4, width=ITEM_W - 60)],
                vertical_alignment=ft.CrossAxisAlignment.START)))

    def section_box(title, rows):
        """One section: a single box holding its title and its items."""
        return ft.Card(content=ft.Container(
            padding=10, width=ITEM_W + 24,
            content=ft.Column([ft.Text(title, size=18,
                                       weight=ft.FontWeight.BOLD)] + rows,
                              spacing=6)))

    def tab_gear(rec, sheet):
        nonlocal ITEM_W
        ITEM_W = max(300, min(340, avail_width() - 34))
        if inventory.ensure_inventory(rec):
            save_record()
        left = [heading("Inventory"),
                big_button("Add item", lambda e: show(add_item_screen),
                           width=300)]
        groups = inventory.grouped(rec)
        if not groups:
            left.append(ft.Text("Nothing in your inventory.", italic=True))
        sections = []
        worn = inventory.equipped_items(rec)
        equipped_box = ft.Card(content=ft.Container(
            padding=10, width=max(ITEM_W + 24, avail_width() - 8),
            content=ft.Column([
                ft.Text(f"⚔️ Equipped ({len(worn)})", size=18,
                        weight=ft.FontWeight.BOLD),
                ft.Text("Equipped weapons are the ones offered under "
                        "Attacks in combat. Armour and a Shield count "
                        "towards your Armor Class.", size=12, italic=True,
                        width=min(FIELD_W + 200, avail_width() - 40)),
                ft.Row([item_row(rec, i) for i in worn] or [
                    ft.Text("Nothing equipped. Use Equip on a weapon or "
                            "armour below.", italic=True)],
                    wrap=True, spacing=8, run_spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.START)],
                spacing=6)))
        for cat, items in groups:
            sections.append(section_box(
                f"{inventory.category_icon(cat)} {cat} ({len(items)})",
                [item_row(rec, i) for i in items]))
        removed = rec.get("removed_items") or []
        right = [None]
        if not removed:
            right.append(ft.Text("Nothing removed yet. Items you remove show "
                                 "up here so you can add them back.",
                                 italic=True, width=ITEM_W))
        for idx, item in enumerate(removed):
            def restore(e, idx=idx):
                inventory.restore_item(rec, idx)
                inv_changed()

            def forget(e, idx=idx):
                rec["removed_items"].pop(idx)
                inv_changed()

            right.append(ft.Card(content=ft.Container(
                padding=8, width=ITEM_W,
                content=ft.Row([
                    ft.Text(inventory.icon_for(item["name"],
                                               item["category"]), size=26),
                    ft.Column([
                        ft.Text(f"{item['name']} (x{item['qty']})", size=15),
                        ft.Text(item["category"], size=12, italic=True),
                        ft.Row([PrimaryButton("Add back", on_click=restore,
                                              height=36),
                                PrimaryButton("Delete for good",
                                              on_click=forget, height=36)],
                               wrap=True, spacing=6)],
                        spacing=3, width=230)],
                    vertical_alignment=ft.CrossAxisAlignment.START))))
        sections.append(section_box("Recently removed", right[1:]))
        return [ft.Row([ft.Column(left, spacing=4)], wrap=True),
                equipped_box,
                ft.Row(sections, wrap=True, spacing=12, run_spacing=12,
                       vertical_alignment=ft.CrossAxisAlignment.START)]

    def qty_screen():
        rec = nav["sheet"]["record"]
        name = nav["sheet"].get("edit_item")
        item = next((i for i in rec.get("inventory", [])
                     if i["name"] == name), None)
        if item is None:
            return sheet_screen()
        field = number_field("Quantity", str(item["qty"]), width=160)
        note = ft.Text("", color="#E57373")

        def apply(value):
            inventory.set_quantity(rec, name, value)
            inv_changed()

        def step(delta):
            def go(e):
                try:
                    now = int(field.value or 0)
                except ValueError:
                    now = item["qty"]
                field.value = str(max(0, now + delta))
                page.update()
            return go

        def save(e):
            try:
                value = int(field.value)
            except (TypeError, ValueError):
                note.value = "Enter a whole number."
                page.update()
                return
            apply(value)

        return [ft.Container(height=20),
                ft.Text(name, size=26, weight=ft.FontWeight.BOLD),
                ft.Text("Set to 0 to remove it (you can add it back "
                        "afterwards).", italic=True),
                ft.Row([PrimaryButton("-1", on_click=step(-1), width=70,
                                      height=44),
                        field,
                        PrimaryButton("+1", on_click=step(1), width=70,
                                      height=44)],
                       alignment=ft.MainAxisAlignment.CENTER),
                note,
                big_button("Save", save, width=240),
                big_button("Cancel", lambda e: show(sheet_screen), width=240)]

    def add_item_screen():
        rec = nav["sheet"]["record"]
        listed = []
        for title, names in equipment_data.names_by_group():
            listed += [f"{n}  ({title})" for n in names]
        pick_f = make_dropdown("Pick from the weapon and armour list",
                               listed, None)
        name_f = ft.TextField(label="Item name (or type your own)",
                              width=FIELD_W)
        qty_f = number_field("Quantity", "1", width=160)
        cat_f = make_dropdown("Section", ["Automatic"] + inventory.CATEGORIES,
                              "Automatic")
        equip_f = ft.Checkbox(label="Equip it now (weapons and armour)",
                              value=True)
        info = ft.Text("", size=12, italic=True, width=FIELD_W)
        note = ft.Text("", color="#E57373")

        def picked(e=None):
            value = pick_f.value or ""
            name = value.split("  (")[0]
            if name:
                name_f.value = name
                cat_f.value = "Automatic"
                info.value = describe_listed(name)
            page.update()

        on_pick(pick_f, picked)

        def typed(e=None):
            name = equipment_data.canonical(name_f.value or "")
            info.value = describe_listed(name) if name else ""
            page.update()

        name_f.on_change = typed

        def save(e):
            name = (name_f.value or "").strip()
            if not name:
                note.value = "Enter a name for the item."
                page.update()
                return
            try:
                qty = max(1, int(qty_f.value or 1))
            except ValueError:
                qty = 1
            cat = cat_f.value if cat_f.value in inventory.CATEGORIES else None
            item = inventory.add_item(rec, name, qty, cat)
            if item and equip_f.value and inventory.equipable(item):
                inventory.equip(rec, item["name"])
            inv_changed()

        return [ft.Container(height=20),
                ft.Text("Add an item", size=26, weight=ft.FontWeight.BOLD),
                ft.Text("Pick a weapon, armour or Shield from the list and "
                        "it comes with its stats; armour you equip changes "
                        "your Armor Class. Or type any item. Leave Section "
                        "on Automatic and it is sorted for you. Adding "
                        "something you already have adds to its quantity.",
                        italic=True, width=FIELD_W),
                pick_f, name_f, info, qty_f, cat_f, equip_f, note,
                big_button("Add to inventory", save, width=260),
                big_button("Cancel", lambda e: show(sheet_screen), width=240)]

    def describe_listed(name):
        """One or two lines about a handbook weapon or armour."""
        what = equipment_data.kind(name)
        if what == "weapon":
            w = equipment_data.weapon(name)
            return (f"{w['category']} {w['melee_ranged'].lower()} weapon: "
                    f"{w['damage']}. {w['properties'] or 'No properties'}. "
                    f"Mastery: {w['mastery']}. {w['weight']}, {w['cost']}.")
        if what in ("armor", "shield"):
            a = equipment_data.armor(name)
            extra = []
            if a["strength"]:
                extra.append(f"Strength {a['strength']}")
            if a["stealth"]:
                extra.append("Stealth Disadvantage")
            return (f"{a['category']}: {equipment_data.armor_ac_text(name)}"
                    + (f", {', '.join(extra)}" if extra else "")
                    + f". {a['weight']}, {a['cost']}.")
        return ""

    def tab_about(rec, sheet):
        out = []
        for title, key in (("Character details", "character_details"),
                           ("Physical characteristics", "physical_characteristics"),
                           ("Personal characteristics", "personal_characteristics"),
                           ("Notes", "notes")):
            filled = {k: v for k, v in (rec.get(key) or {}).items() if v}
            if filled:
                out.append(heading(title))
                for label, value in filled.items():
                    out.append(ft.Text(f"{label}: {value}", width=FIELD_W))
        return out or [ft.Text("No details, appearance or notes were filled "
                               "in for this character.", italic=True,
                               width=FIELD_W)]

    def sheet_screen():
        rec = nav["sheet"]["record"]
        tab = nav["sheet"]["tab"]
        sheet = build_sheet(rec)
        tabs = [t for t in SHEET_TABS
                if t != "Prepare Spells" or sheet.get("spell")]
        builders = {"Overview": tab_overview,
                    "Prepare Spells": tab_spells, "Features": tab_features,
                    "Gear": tab_gear, "About": tab_about}
        buttons = [PrimaryButton(t, width=190 if t == "Prepare Spells" else 130,
                                 height=44,
                                 disabled=(t == tab),
                                 on_click=lambda e, t=t: set_sheet_tab(t))
                   for t in tabs]
        return ([ft.Container(height=20),
                 ft.Text(rec.get("name", "Character"), size=32,
                         weight=ft.FontWeight.BOLD),
                 ft.Text(headline(rec) + (f", {rec['background']}"
                                          if rec.get("background") else ""),
                         italic=True),
                 ft.Row(buttons, wrap=True,
                        alignment=ft.MainAxisAlignment.CENTER),
                 ft.Container(height=6),
                 big_button("Enter Combat", enter_combat, width=240),
                 ft.Container(height=10)]
                + builders[tab](rec, sheet)
                + [ft.Container(height=20),
                   ft.Row([big_button("Back to the list",
                                      lambda e: show(load_screen), width=240),
                           big_button("Home",
                                      lambda e: show(start_screen), width=240)],
                          wrap=True, alignment=ft.MainAxisAlignment.CENTER)])

    # ======================================================================
    # COMBAT
    # Three circles (Movement, Action, Bonus Action). Tap one to see what
    # you can do with it; using something turns the circle red until you
    # press "New turn". combat.py works out the options and what to roll.
    # ======================================================================

    COMBAT_FREE = "#2E7D32"
    COMBAT_USED = "#C62828"

    def enter_combat(e=None):
        rec = nav["sheet"]["record"]
        sheet = build_sheet(rec)
        nav["combat"] = {
            "used": {part: False for part in TURN_PARTS},
            "options": combat_options(rec, sheet, SPELLS, SPECIES_DATA),
            "part": None, "current": None, "pending": None,
            "tabs": {}, "role": "All"}
        nav["combat"]["used"]["Reaction"] = False
        show(combat_hub)

    def rebuild_options():
        """Rebuild the combat cards (some only show while an effect is
        active, e.g. a beast form's attacks)."""
        state = nav.get("combat")
        if state:
            rec = nav["sheet"]["record"]
            state["options"] = combat_options(rec, build_sheet(rec), SPELLS,
                                              SPECIES_DATA)

    def exit_combat(e=None):
        nav["combat"] = None
        show(sheet_screen)

    def new_turn(e=None):
        nav["combat"]["used"] = {part: False
                                 for part in TURN_PARTS + ["Reaction"]}
        rec = nav["sheet"]["record"]
        if rec.get("form", {}).get("pending"):   # the new form starts now
            rec["form"]["pending"] = False
            save_record()
            rebuild_options()
        show(combat_screen)

    def revert_form(back=None):
        rec = nav["sheet"]["record"]
        rec.pop("form", None)
        rec["effects"] = [x for x in rec.get("effects", [])
                          if not x.get("form")]
        save_record()
        rebuild_options()
        show(back or combat_screen)

    def form_effect_lines(rec, form):
        """The notes of the active effect that goes with a form (a beast's
        AC, speed and passive traits)."""
        for eff in rec.get("effects", []):
            if eff.get("name") == form.get("name"):
                return list(eff.get("entry", {}).get("notes", []))
        return []

    def form_box(back=None):
        """'Current form' card, only for characters who can change form."""
        state = nav["combat"]
        rec = nav["sheet"]["record"]
        form = rec.get("form")
        name = form["name"] if form else "Default form"
        note = None
        if form and form.get("pending"):
            note = (f"{name} begins on your next turn (press New turn). "
                    "Its extra actions unlock then.")
            name = "Default form"
        rows = [ft.Text("CURRENT FORM", size=11, weight=ft.FontWeight.BOLD),
                ft.Text(name, size=20, weight=ft.FontWeight.BOLD)]
        if note:
            rows.append(ft.Text(note, size=13, italic=True, width=300))
        if form and not form.get("pending") and form["name"].startswith(
                "Wild Shape:"):
            rows += [ft.Text(line, size=13, width=300)
                     for line in form_effect_lines(rec, form)]
        if form:
            rows.append(ft.TextButton("Revert to default form",
                                      on_click=lambda e: revert_form(back)))
        raging = bool(form) and form["name"].startswith("Rage")
        beast = bool(form) and not form.get("pending") and form[
            "name"].startswith(("Wild Shape:", "Rage:"))
        starry = bool(form) and not form.get("pending") and form[
            "name"].startswith("Starry Form")
        look = form.get("look") if form and not form.get("pending") else None
        if look and not (raging or beast or starry):
            rows[1] = ft.Text(f"{look[0]} {name}", size=20,
                              weight=ft.FontWeight.BOLD)
        if raging:
            rows[1] = ft.Text(("🐾 " if beast else "") + "💢 " + name,
                              size=20, weight=ft.FontWeight.BOLD)
        elif beast:
            rows[1] = ft.Text("🐾 " + name, size=20,
                              weight=ft.FontWeight.BOLD)
        return ft.Container(content=ft.Column(rows, spacing=4), width=340,
                            padding=12, border_radius=10,
                            bgcolor=tint(look[1], 0.4) if look and not (
                                raging or beast or starry) else
                            tint(BEAST_BROWN) if beast else
                            tint(RAGE_RED, 0.4) if raging else
                            tint(STARRY_PURPLE, 0.5) if starry else "#2B2B2B")

    def back_to_combat(e=None):
        nav["combat"]["current"] = None
        show(combat_screen)

    def open_part(part):
        nav["combat"]["part"] = part
        show(combat_list_screen)

    def combat_circle(part):
        used = nav["combat"]["used"][part]
        circle = ft.Container(
            content=ft.Text(part, size=18, weight=ft.FontWeight.BOLD,
                            color="white", text_align=ft.TextAlign.CENTER),
            width=140, height=140, border_radius=70, alignment=CENTER,
            bgcolor=COMBAT_USED if used else COMBAT_FREE,
            on_click=lambda e, part=part: open_part(part), ink=True)
        return ft.Column([
            circle,
            ft.Text(("Used" if part == "Reaction" else "Used this turn")
                    if used else "Tap to choose", size=12,
                    italic=True)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4)

    def defensive_features(rec):
        """[(name, sentence)] resistances, immunities and save advantages
        from species traits and class features."""
        pattern = re.compile(r"[^.]*\b(Resistance to|Immunity|Immune|"
                             r"Advantage on (?:\w+ )?saving throws?)[^.]*\.")
        found = []
        info = SPECIES_DATA.get(rec.get("species"), {})
        have = rec.get("species_details", {}).get("traits", [])
        ancestry = rec.get("species_choices", {}).get("ancestry")
        dtype = next((o.get("damage_type") for c in info.get("choices", [])
                      if c.get("key") == "ancestry"
                      for o in c.get("options", [])
                      if o["name"] == ancestry), None)
        for trait in info.get("traits", []):
            if trait["name"] not in have:
                continue
            if trait["name"] == "Damage Resistance" and dtype:
                found.append((trait["name"],
                              f"You have Resistance to {dtype} damage."))
                continue
            match = pattern.search(" ".join(trait["text"]))
            if match:
                found.append((trait["name"], match.group(0).strip()))
        for _level, name, text in class_feature_texts(rec):
            match = pattern.search(text)
            if match:
                found.append((name, match.group(0).strip()))
        return found

    # ---- hit points, death saves, buffs and debuffs (saved in the file) ----
    def hp_now(rec, sheet):
        return min(int(rec.get("hp_current", sheet["hp"])), sheet["hp"])

    def hp_change(kind, amount_field):
        rec = nav["sheet"]["record"]
        sheet = build_sheet(rec)
        try:
            n = int(amount_field.value or 0)
        except ValueError:
            n = 0
        if n <= 0:
            return
        cur, temp = hp_now(rec, sheet), int(rec.get("hp_temp", 0))
        if kind == "damage":
            absorbed = min(temp, n)       # temporary hit points go first
            temp -= absorbed
            cur = max(0, cur - (n - absorbed))
        elif kind == "heal":
            if cur == 0 and n > 0:
                rec["death_saves"] = {"success": 0, "fail": 0}
            cur = min(sheet["hp"], cur + n)
        else:                             # temporary hit points don't stack
            temp = max(temp, n)
        rec["hp_current"], rec["hp_temp"] = cur, temp
        save_record()
        show(combat_hub)

    def hp_card(rec, sheet):
        cur, mx = hp_now(rec, sheet), sheet["hp"]
        temp = int(rec.get("hp_temp", 0))
        colour = ("#E53935" if cur == 0 else "#FB8C00" if cur * 2 <= mx
                  else None)
        state = ("Down! Make death saving throws." if cur == 0 else
                 "Bloodied (half or fewer)" if cur * 2 <= mx else " ")
        amount = number_field("Amount", width=130)
        return ft.Card(content=ft.Container(
            padding=10, width=400, content=ft.Column([
                ft.Text("HIT POINTS", size=11, weight=ft.FontWeight.BOLD),
                ft.Row([ft.Text(f"{cur} / {mx}", size=34,
                                weight=ft.FontWeight.BOLD, color=colour),
                        ft.Text(f"+{temp} temp" if temp else "no temp HP",
                                size=14, italic=not temp)],
                       spacing=14, vertical_alignment=ft.CrossAxisAlignment.END),
                ft.Text(state, size=12, color=colour),
                ft.Row([amount,
                        ft.TextButton("Damage",
                                      on_click=lambda e: hp_change("damage", amount)),
                        ft.TextButton("Heal",
                                      on_click=lambda e: hp_change("heal", amount)),
                        ft.TextButton("Temp HP",
                                      on_click=lambda e: hp_change("temp", amount))],
                       spacing=2, wrap=True)], spacing=4)))

    def toggle_death(kind, index):
        rec = nav["sheet"]["record"]
        saves = rec.setdefault("death_saves", {"success": 0, "fail": 0})
        count = saves.get(kind, 0)
        saves[kind] = index + 1 if index >= count else index
        save_record()
        show(combat_hub)

    def clear_death(e=None):
        nav["sheet"]["record"]["death_saves"] = {"success": 0, "fail": 0}
        save_record()
        show(combat_hub)

    def death_card(rec):
        saves = rec.get("death_saves", {})

        def squares(kind, colour):
            count = saves.get(kind, 0)
            return ft.Row([ft.Container(
                width=30, height=30, border_radius=4, ink=True,
                bgcolor=colour if i < count else "#3A3A3A",
                on_click=lambda e, k=kind, i=i: toggle_death(k, i))
                for i in range(3)], spacing=6)

        return ft.Card(content=ft.Container(
            padding=10, width=250, content=ft.Column([
                ft.Text("DEATH SAVING THROWS", size=11,
                        weight=ft.FontWeight.BOLD),
                ft.Row([ft.Text("Successes", width=80, size=13),
                        squares("success", "#2E7D32")], spacing=6),
                ft.Row([ft.Text("Failures", width=80, size=13),
                        squares("fail", "#C62828")], spacing=6),
                ft.Text("At 0 HP, roll a d20 each turn: 10 or more is a "
                        "success, 9 or less a failure (a 1 counts as two "
                        "failures, a 20 brings you back with 1 HP). Three "
                        "successes: stable. Three failures: dead.", size=10,
                        italic=True),
                ft.TextButton("Clear", on_click=clear_death)], spacing=4)))

    def add_effect(name, kind):
        name = (name or "").strip()
        if not name:
            return
        rec = nav["sheet"]["record"]
        effects = rec.setdefault("effects", [])
        match = next((e for e in effects if e["name"] == name), None)
        if name == "Exhaustion":
            if match:
                match["level"] = min(6, match.get("level", 1) + 1)
            else:
                effects.append({"name": name, "kind": "debuff", "level": 1})
        elif not match:
            effects.append({"name": name, "kind": CATALOG[name]["kind"]
                            if name in CATALOG else kind})
        save_record()
        rebuild_options()
        show(combat_hub)

    def remove_effect(index):
        effects = nav["sheet"]["record"].get("effects", [])
        if 0 <= index < len(effects):
            effect = effects[index]
            if effect["name"] == "Exhaustion" and effect.get("level", 1) > 1:
                effect["level"] -= 1
            else:
                effects.pop(index)
                if effect.get("form"):
                    nav["sheet"]["record"].pop("form", None)
            save_record()
        show(combat_hub)

    def effects_box(rec):
        rows = []
        for i, effect in enumerate(rec.get("effects", [])):
            good = effect["kind"] == "buff"
            shade = GREEN if good else "#E53935"
            rows.append(ft.Column([
                ft.Row([ft.Text("▲" if good else "▼", color=shade, width=20),
                        ft.Text(effect_label(effect), width=230, size=14,
                                weight=ft.FontWeight.W_500, color=shade),
                        ft.TextButton("✕",
                                      on_click=lambda e, i=i: remove_effect(i))],
                       spacing=2),
                ft.Text(describe(effect), size=12, width=300)], spacing=0))
        if not rows:
            rows.append(ft.Text("Nothing active.", italic=True, size=13))
        buff_dd = ft.Dropdown(label="Add a buff", width=300,
                              options=[Option(o) for o in BUFFS])
        debuff_dd = ft.Dropdown(label="Add a debuff or condition", width=300,
                                options=[Option(o) for o in DEBUFFS])
        on_pick(buff_dd, lambda e: add_effect(buff_dd.value, "buff"))
        on_pick(debuff_dd, lambda e: add_effect(debuff_dd.value, "debuff"))
        custom = ft.TextField(label="Something else", width=300)
        rows += [buff_dd, debuff_dd, custom, ft.Row([
            ft.TextButton("Add as buff",
                          on_click=lambda e: add_effect(custom.value, "buff")),
            ft.TextButton("Add as debuff",
                          on_click=lambda e: add_effect(custom.value, "debuff"))])]
        return box("Buffs & debuffs", rows)

    def effects_summary_card(eff):
        """What your active effects are doing to your numbers right now."""
        if not eff["lines"]:
            return []
        rows = [ft.Text("What your effects are doing", size=18,
                        weight=ft.FontWeight.BOLD)]
        for head, text in eff["lines"]:
            rows.append(ft.Text(f"{head}: {text}", size=13,
                             width=min(640, FIELD_W + 160)))
        return [ft.Card(content=ft.Container(
            padding=10, width=min(680, FIELD_W + 200), content=ft.Column(rows, spacing=3)))]

    def combat_hub():
        """First screen of combat: everything that keeps you alive."""
        rec = nav["sheet"]["record"]
        sheet = build_sheet(rec)
        feats = defensive_features(rec)
        eff = apply_effects(rec, sheet)
        defences = []
        if eff["resist"]:
            defences.append(ft.Text(
                "From your effects", size=14, weight=ft.FontWeight.W_500,
                width=300))
            defences.append(ft.Text("Resistance to " + ", ".join(
                eff["resist"]) + ".", size=12, width=300))
        from_pdf = rec.get("pdf_defences", [])
        save_mods = rec.get("pdf_save_modifiers", [])
        if from_pdf or save_mods:
            # An imported sheet is the truth, so its text replaces the
            # traits worked out here (they would only repeat it).
            feats = []
            if from_pdf:
                defences.append(ft.Text("Defences", size=14,
                                        weight=ft.FontWeight.W_500, width=300))
                defences += [ft.Text(line, size=12, width=300)
                             for line in from_pdf]
            if save_mods:
                defences.append(ft.Text("Saving throw modifier bonus",
                                        size=14, weight=ft.FontWeight.W_500,
                                        width=300))
                defences += [ft.Text(line, size=12, width=300)
                             for line in save_mods]
        for name, line in feats:
            defences.append(ft.Text(name, size=14, weight=ft.FontWeight.W_500,
                                    width=300))
            defences.append(ft.Text(line, size=12, width=300))
        defences.append(ft.Text(
            "Some of these only apply in certain situations. Open the "
            "feature's description to check.", size=11, italic=True,
            width=300)) if (feats or from_pdf or save_mods) else defences.append(
            ft.Text("No resistances or save bonuses recorded.", italic=True,
                    size=13, width=300))
        return [
            ft.Container(width=GRID_W, content=ft.Row([
                PrimaryButton("← Exit Combat", width=160, height=40,
                              on_click=exit_combat),
                big_button("It's your turn!", lambda e: show(combat_screen),
                           width=220)],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN)),
            ft.Text("Combat: your defences", size=28,
                    weight=ft.FontWeight.BOLD),
            ft.Text(f"{rec.get('name', 'Character')}, {sheet['headline']}",
                    italic=True),
            form_box(combat_hub),
            ft.Row([
                tile("ARMOR CLASS", eff["ac"],
                     f"{eff['ac_delta']:+d} from effects" if eff["ac_delta"]
                     else "estimate"),
                tile("SPEED", f"{eff['speed']} ft.",
                     "changed by effects" if eff["speed_delta"] else None),
                tile("INITIATIVE", signed(sheet["initiative"])),
                death_card(rec),
                hp_card(rec, sheet)],
                wrap=True, spacing=8, run_spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.START,
                alignment=ft.MainAxisAlignment.CENTER),
            ft.Text(f"Armor Class: {sheet['ac_note']}. Magic items aren't "
                    "counted.", italic=True, size=12, width=FIELD_W),
            *effects_summary_card(eff),
            ft.Row([saves_box(sheet, eff),
                    box("Resistances & defensive traits", defences),
                    effects_box(rec)],
                   wrap=True, spacing=20,
                   vertical_alignment=ft.CrossAxisAlignment.START,
                   alignment=ft.MainAxisAlignment.CENTER),
        ]

    def combat_screen():
        rec = nav["sheet"]["record"]
        return [
            ft.Container(height=30),
            ft.Text("Combat", size=28, weight=ft.FontWeight.BOLD),
            ft.Text(f"{rec.get('name', 'Character')}: tap Movement, Action "
                    "Bonus Action or Reaction to see what you can do. A circle "
                    "turns "
                    "red when you've used it.", italic=True, width=FIELD_W),
            *([form_box(combat_screen)] if form_box() else []),
            ft.Container(height=20),
            ft.Row([combat_circle(part) for part in TURN_PARTS + ["Reaction"]],
                   wrap=True,
                   spacing=30, run_spacing=20,
                   alignment=ft.MainAxisAlignment.CENTER),
            ft.Container(height=30),
            ft.Row([big_button("New turn", new_turn, width=200),
                    big_button("My defences", lambda e: show(combat_hub),
                               width=200),
                    big_button("Exit Combat", exit_combat, width=200)],
                   wrap=True, alignment=ft.MainAxisAlignment.CENTER),
        ]

    CARD_W = 340   # option cards sit side by side
    LEFT_W = 330   # the info column (uses left, spell numbers)
    GRID_W = 3 * CARD_W + 2 * 12 + 20          # cards alone: three across
    SIDE_GRID_W = 2 * CARD_W + 12 + 20         # cards beside the info: two

    def card_grid(cards, width=None):
        width = width or GRID_W
        return ft.Row(cards, wrap=True, spacing=12, run_spacing=12,
                      alignment=ft.MainAxisAlignment.START,
                      vertical_alignment=ft.CrossAxisAlignment.START,
                      width=width)

    def side_by_side(left, right):
        """Info on the left, option cards on the right."""
        return ft.Row([
            ft.Column(left, spacing=8, width=LEFT_W + 10),
            ft.Column(right, spacing=8, width=SIDE_GRID_W)],
            wrap=True, spacing=20,
            vertical_alignment=ft.CrossAxisAlignment.START,
            alignment=ft.MainAxisAlignment.CENTER)

    def diagonal_fill(colours):
        """Container fill for one colour, or a hard diagonal split of several
        (top-left to bottom-right).  Returns a dict of Container arguments."""
        if len(colours) == 1:
            return {"bgcolor": colours[0]}
        try:
            n = len(colours)
            stops, shades = [], []
            for i, c in enumerate(colours):
                shades += [c, c]
                stops += [i / n, (i + 1) / n]
            return {"gradient": ft.LinearGradient(
                begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                colors=shades, stops=stops)}
        except Exception:   # an unusual Flet version: fall back to one colour
            return {"bgcolor": colours[0]}

    def card_style(option):
        """(colours, symbols, damage kinds) for an option or spell."""
        kinds = damage_types(option)
        role = ROLE_STYLE.get(option.get("role")
                              or (option.get("spell") or {}).get("role"))
        symbols = "".join(DAMAGE_TYPES[k][0] for k in kinds) + (
            role[0] if role else "")
        if option["group"] == "Movement" or option["name"] in (
                "Dash", "Disengage"):
            symbols += "🏃"
        colours = ([DAMAGE_TYPES[k][1] for k in kinds] if kinds
                   else [role[1]] if role else [])
        if option.get("starry"):      # Starry Form: dark purple
            colours = [STARRY_PURPLE]
        if option.get("look"):        # a form with its own symbol and colour
            colours, symbols = [option["look"][1]], option["look"][0] + symbols
        if option.get("rage"):        # Rage: red
            colours, symbols = [RAGE_RED], "💢" + symbols
        if option.get("beast"):       # animal forms: brown, with a paw print
            colours, symbols = [BEAST_BROWN], "🐾" + symbols.replace("🧰", "")
        return colours, symbols, kinds

    def framed_card(colours, children):
        """A card tinted (and outlined) in the damage colour(s)."""
        inner = ft.Container(
            padding=12, width=CARD_W - 4, border_radius=8,
            **(diagonal_fill([tint(c) for c in colours]) if colours else {}),
            content=ft.Column(children, spacing=6))
        if not colours:
            return ft.Card(content=inner)
        # a coloured outline: a thin frame of the damage colour around it
        return ft.Card(content=ft.Container(
            padding=2, border_radius=10, **diagonal_fill(colours),
            content=inner))

    def combat_option_card(part, option):
        colours, symbols, kinds = card_style(option)
        title = [ft.Text(option["name"] + (
            f"  [{option['spell']['role']}]"
            if option.get("spell") and option["spell"]["role"] else ""),
            size=17, weight=ft.FontWeight.BOLD)]
        if symbols:
            title.append(ft.Text(symbols, size=18, tooltip=", ".join(kinds)))
        top = ft.Row(title, spacing=6, wrap=True)
        return framed_card(colours, [
            with_details(
                top,
                (option["summary"], lambda o=option: [
                    ft.Text(line, width=CARD_W - 40)
                    for line in o["detail"]] or [ft.Text("No more details.")]),
                CARD_W),
            PrimaryButton("Use", width=140, height=44,
                          on_click=lambda e, o=option, p=part:
                          use_option(p, o))])

    # ---- spell slots: one circle per slot, red once it's used ----
    def slots_used_of(level):
        rec = nav["sheet"]["record"]
        return int(rec.get("slots_used", {}).get(str(level), 0))

    def set_slots_used(level, count):
        rec = nav["sheet"]["record"]
        rec.setdefault("slots_used", {})[str(level)] = max(0, count)
        save_record()

    def toggle_slot(level, index):
        # tapping a green circle uses a slot, tapping a red one gives it back
        used = slots_used_of(level)
        set_slots_used(level, used + 1 if index >= used else used - 1)
        show(combat_list_screen)

    def take_rest(kind):
        rec = nav["sheet"]["record"]
        rest(rec, build_sheet(rec), kind)
        save_record()
        show(combat_list_screen)

    def rest_buttons():
        return ft.Row([
            ft.TextButton("Short rest", on_click=lambda e: take_rest("short")),
            ft.TextButton("Long rest",
                          on_click=lambda e: take_rest("long"))])

    def uses_left(key):
        rec = nav["sheet"]["record"]
        for pool, used in pool_table(rec, build_sheet(rec)):
            if pool["key"] == key:
                return pool["total"] - used
        return 0

    def set_uses_used(key, count):
        rec = nav["sheet"]["record"]
        rec.setdefault("uses_used", {})[key] = max(0, count)
        save_record()

    def toggle_use(key, index, used):
        set_uses_used(key, used + 1 if index >= used else used - 1)
        show(combat_list_screen)

    def pool_panel():
        """Class abilities with limited uses: a circle per charge."""
        rec = nav["sheet"]["record"]
        rows = []
        for pool, used in pool_table(rec, build_sheet(rec)):
            circles = [ft.Container(
                width=30, height=30, border_radius=15, ink=True,
                bgcolor=COMBAT_USED if i < used else COMBAT_FREE,
                on_click=lambda e, k=pool["key"], i=i, u=used:
                toggle_use(k, i, u)) for i in range(pool["total"])]
            rows.append(ft.Column([
                ft.Row([ft.Text(pool["name"], weight=ft.FontWeight.W_500),
                        ft.Text(f"{pool['total'] - used} of {pool['total']} "
                                "left", size=12)], spacing=10),
                ft.Row(circles, spacing=6, wrap=True),
                ft.Text(pool["recharge"], size=11, italic=True)], spacing=2))
        if not rows:
            return []
        return [ft.Card(content=ft.Container(
            padding=12, width=LEFT_W, content=ft.Column([
                ft.Text("Uses left", size=18, weight=ft.FontWeight.BOLD),
                ft.Text("A circle turns red when that use is spent. Using an "
                        "ability spends one automatically. Tap a circle to "
                        "spend or restore one by hand.", size=11,
                        italic=True),
                *rows, rest_buttons()], spacing=6)))]

    def spell_header():
        rec = nav["sheet"]["record"]
        info = build_sheet(rec).get("spell")
        if not info:
            return []
        mod = info["mod"]
        def cell(label, value):
            return ft.Container(
                width=(LEFT_W - 24 - 8) // 2, height=64, border_radius=8,
                bgcolor="#262626", alignment=_center(),
                content=ft.Column([
                    ft.Text(label, size=11, weight=ft.FontWeight.BOLD),
                    ft.Text(str(value), size=22, weight=ft.FontWeight.BOLD)],
                    spacing=0, tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER))
        return [ft.Card(content=ft.Container(
            padding=12, width=LEFT_W, content=ft.Column([
                ft.Text("Spellcasting", size=18, weight=ft.FontWeight.BOLD),
                ft.Row([cell("ABILITY", info["ability"]),
                        cell("MODIFIER", signed(mod))], spacing=8),
                ft.Row([cell("SPELL ATTACK", signed(info["attack"])),
                        cell("SAVE DC", info["dc"])], spacing=8)],
                spacing=8)))]

    def slot_panel():
        rows = []
        for level, total, used in slot_table(nav["sheet"]["record"]):
            circles = [ft.Container(
                width=30, height=30, border_radius=15, ink=True,
                bgcolor=COMBAT_USED if i < used else COMBAT_FREE,
                on_click=lambda e, lv=level, i=i: toggle_slot(lv, i))
                for i in range(total)]
            rows.append(ft.Column([
                ft.Row([ft.Text(f"Level {level}", weight=ft.FontWeight.W_500),
                        ft.Text(f"{total - used} of {total} left", size=12)],
                       spacing=10),
                ft.Row(circles, spacing=6, wrap=True)], spacing=2))
        if not rows:
            return []
        return [ft.Card(content=ft.Container(
            padding=12, width=LEFT_W, content=ft.Column([
                ft.Text("Spell slots", size=18, weight=ft.FontWeight.BOLD),
                ft.Text("A circle turns red when that slot is used. Tap one "
                        "to use or restore a slot by hand.", size=11,
                        italic=True),
                *rows,
                rest_buttons()], spacing=6)))]

    def set_combat_tab(part, tab):
        nav["combat"]["tabs"][part] = tab
        show(combat_list_screen)

    def set_role_filter(role):
        nav["combat"]["role"] = role
        show(combat_list_screen)

    def tab_buttons(part, tabs, current):
        return ft.Row([PrimaryButton(t, width=190, height=44,
                                     disabled=(t == current),
                                     on_click=lambda e, t=t:
                                     set_combat_tab(part, t))
                       for t in tabs], wrap=True,
                      alignment=ft.MainAxisAlignment.CENTER)

    def section_banner(title, note="", width=None):
        return ft.Container(
            width=width or SIDE_GRID_W - 20, padding=10, border_radius=8,
            bgcolor="#2B2B2B",
            content=ft.Row([
                ft.Text(title, size=20, weight=ft.FontWeight.BOLD),
                ft.Text(note, size=13, italic=True)],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

    def ability_sections(part, options, width):
        """Character abilities, grouped by what they spend: one banner per
        limited-use ability (Channel Divinity...), then everything else."""
        rec = nav["sheet"]["record"]
        pools = [(p, p["total"] - u) for p, u in
                 pool_table(rec, build_sheet(rec))]
        sections = []
        for pool, left in pools:
            mine = [o for o in options if o.get("pool") == pool["key"]]
            if mine:
                sections.append((pool["name"], f"each use spends 1 charge "
                                 f"({left} of {pool['total']} left)", mine))
        taken = {id(o) for _, _, os in sections for o in os}
        for group, title in (("Class features", "Other class features"),
                             ("Species traits", "Species traits")):
            mine = [o for o in options if o["group"] == group
                    and id(o) not in taken]
            if mine:
                sections.append((title if sections else
                                 title.replace("Other c", "C"),
                                 "no charges to track", mine))
        out = []
        for title, note, mine in sections:
            out.append(ft.Container(height=6))
            out.append(section_banner(title, note))
            out.append(card_grid([combat_option_card(part, o) for o in mine],
                                 width))
        return out

    def spell_tab_controls(part, options):
        role = nav["combat"]["role"]
        left = spell_header() + slot_panel()
        shown = [o for o in options
                 if role == "All" or o["spell"]["role"] == role]
        right = [ft.Row([
            PrimaryButton(r, width=150, height=40, disabled=(r == role),
                          on_click=lambda e, r=r: set_role_filter(r))
            for r in ("All", "Damage", "Utility", "Defence")],
            wrap=True, spacing=8, run_spacing=6, width=SIDE_GRID_W)]
        if not shown:
            right.append(ft.Text(f"No {role.lower()} spells for this part "
                                 "of your turn.", italic=True,
                                 width=SIDE_GRID_W))
        by_level = {}
        for option in sorted(shown, key=lambda o: (o["spell"]["level"],
                                                    o["name"])):
            by_level.setdefault(option["spell"]["level"], []).append(option)
        for level, group in by_level.items():
            left_now = {lv: t - u for lv, t, u in slot_table(
                nav["sheet"]["record"])}
            note = ("no spell slot needed" if level == 0 else
                    f"{left_now[level]} slot{'s' if left_now[level] != 1 else ''}"
                    " left" if level in left_now else "")
            right.append(ft.Container(height=6))
            right.append(section_banner("Cantrips" if level == 0
                                        else f"Level {level}", note))
            right.append(card_grid([combat_option_card(part, o)
                                    for o in group], SIDE_GRID_W))
        return left, right

    def combat_list_screen():
        state = nav["combat"]
        part = state["part"]
        out = [ft.Container(width=GRID_W, content=PrimaryButton(
                   "← Back", width=120, height=40, on_click=back_to_combat)),
               ft.Text(part, size=28, weight=ft.FontWeight.BOLD)]
        if form_box():
            out.append(form_box(combat_list_screen))
        if state.get("notice"):
            out.append(ft.Text(state["notice"], color="red", size=16,
                               width=FIELD_W))
            state["notice"] = None
        options = list(state["options"][part])
        if state["used"][part]:
            options = []
            out.append(ft.Text(
                (f"You've already used your {part} this turn." if part !=
                 "Reaction" else "You've already used your Reaction.")
                + " Press New turn on the combat screen to reset it.",
                italic=True, width=FIELD_W))
        tabs = tabs_for(options)
        tab = state["tabs"].get(part)
        if tab not in tabs:
            tab = tabs[0] if tabs else None
        if tabs:
            if len(tabs) > 1:
                out.append(tab_buttons(part, tabs, tab))
            out.append(ft.Text("Tap Use on what you want to do. Tap Details "
                               "to read the rules for it.", italic=True,
                               width=FIELD_W))
            in_tab = [o for o in options
                      if TAB_OF_GROUP.get(o["group"], o["group"]) == tab]
            if tab == "Reactions":
                out.append(ft.Text(
                    "A Reaction is used outside your own turn, once per "
                    "round. It comes back when your next turn starts "
                    "(press New turn).", italic=True, width=FIELD_W))
            if tab == "Spells":
                left, right = spell_tab_controls(part, in_tab)
                out.append(side_by_side(left, right))
            elif tab == "Character abilities":
                right = ability_sections(part, in_tab, SIDE_GRID_W)
                out.append(side_by_side(pool_panel(), right)
                           if pool_panel() else side_by_side([], right))
            elif tab == "Reactions":
                left = (slot_panel() if any(o.get("spell") for o in in_tab)
                        else []) + pool_panel()
                grid = card_grid([combat_option_card("Reaction", o)
                                  for o in in_tab], SIDE_GRID_W)
                out.append(side_by_side(left, [grid]) if left else grid)
            else:
                out.append(card_grid([combat_option_card(part, o)
                                      for o in in_tab]))
        return out

    def current_effects():
        rec = nav["sheet"]["record"]
        return apply_effects(rec, build_sheet(rec))

    def effect_lines_for(option):
        """Lines telling the player how their effects change this roll."""
        eff = current_effects()
        words = {"adv": "Advantage", "dis": "Disadvantage",
                 "cancel": "Advantage and Disadvantage cancel out: roll "
                           "normally"}
        gate = option.get("gate") or {}
        lines = []
        if gate.get("question") == "Did you hit?":
            if eff["attack"]:
                lines.append(f"Your attack roll has {words[eff['attack']]} "
                             f"({', '.join(dict.fromkeys(eff['sources'].get('attack', [])))}).")
            if eff["attack_dice"]:
                lines.append("Add " + ", ".join(eff["attack_dice"]) + " to "
                             "the roll.")
            if eff["exhaustion"]:
                lines.append(f"Subtract {2 * eff['exhaustion']} (Exhaustion).")
        elif "skill bonus" in option.get("intro", ""):
            if eff["check"]:
                lines.append(f"Your check has {words[eff['check']]} "
                             f"({', '.join(dict.fromkeys(eff['sources'].get('check', [])))}).")
            if eff["check_dice"]:
                lines.append("You can add " + ", ".join(eff["check_dice"])
                             + ".")
            if eff["exhaustion"]:
                lines.append(f"Subtract {2 * eff['exhaustion']} (Exhaustion).")
        if option["name"] == "Move" and eff["speed_delta"]:
            lines.append(f"Your Speed is really {eff['speed']} feet right "
                         "now because of your effects.")
        return lines

    def use_option(part, option):
        eff = current_effects()
        if eff["incap"] and part != "Movement":
            nav["combat"]["notice"] = (
                "You can't do that: you have a condition that stops you "
                "taking actions, Bonus Actions or Reactions ("
                + ", ".join(dict.fromkeys(eff["sources"]["incap"]))
                + "). Remove it on the defences page when it ends.")
            show(combat_list_screen)
            return
        if part == "Movement" and eff["speed"] == 0 and option["name"] in (
                "Move", "Jump", "Stand up from prone"):
            nav["combat"]["notice"] = (
                "Your Speed is 0, so you can't move ("
                + ", ".join(dict.fromkeys(eff["sources"].get("speed", [])))
                + ").")
            show(combat_list_screen)
            return
        if part == "Reaction" and nav["combat"]["used"].get("Reaction"):
            nav["combat"]["notice"] = (
                "You've already used your Reaction. It comes back when your "
                "next turn starts (press New turn).")
            show(combat_list_screen)
            return
        key = option.get("pool")
        need = option.get("cost", 1)
        if key and uses_left(key) < need:
            nav["combat"]["notice"] = (
                (f"You have no {key} charges left." if need == 1 else
                 f"You don't have enough {key} left (need {need}).")
                + " Take a rest (or tap a red circle to give one back) "
                "before using it again.")
            show(combat_list_screen)
            return
        for extra in option.get("extra_pools", []):
            if uses_left(extra) < 1:
                nav["combat"]["notice"] = (
                    f"You have no {extra} charges left. Take a rest first.")
                show(combat_list_screen)
                return
        if key and option.get("points"):
            nav["combat"]["pending"] = {"part": part, "option": option}
            show(points_screen)
            return
        info = option.get("spell")
        if info and info["level"] > 0 and not key:  # pick the slot first
            nav["combat"]["pending"] = {"part": part, "option": option}
            show(slot_choice_screen)
        else:
            do_use(part, option, None)

    def do_use(part, option, slot):
        state = nav["combat"]
        state["pending"] = None
        if not option.get("free"):
            state["used"][part] = True
        rec = nav["sheet"]["record"]
        key = option.get("pool")
        if key:
            set_uses_used(key, rec.get("uses_used", {}).get(key, 0)
                          + option.get("cost", 1))
        if option.get("gain_pool"):
            gk = option["gain_pool"]
            set_uses_used(gk, rec.get("uses_used", {}).get(gk, 0) - 1)
        for extra in option.get("extra_pools", []):
            set_uses_used(extra, rec.get("uses_used", {}).get(extra, 0) + 1)
        before = [dict(e) for e in rec.get("effects", [])]
        form_before = dict(rec["form"]) if rec.get("form") else None
        effects = rec.setdefault("effects", [])
        added = option.get("adds_effect")
        form_name = option.get("form") or (
            added["name"] if added and added["name"].startswith(
                ("Starry Form", "Wild Shape:")) else None)
        if form_name:      # a new form replaces the old one
            option = dict(option, form=form_name)
            effects[:] = [e for e in effects if not e.get("form")]
            rec["form"] = {"name": form_name,
                           "pending": FORM_STARTS_NEXT_TURN}
            if option.get("look"):
                rec["form"]["look"] = list(option["look"])
        for prefix in (option.get("replaces"), option.get("removes_effect")):
            if prefix:
                effects[:] = [e for e in effects
                              if not e["name"].startswith(prefix)]
        if added and not any(e["name"] == added["name"] for e in effects):
            effects.append({"name": added["name"], "kind": added["kind"],
                            "entry": added.get("entry", {}),
                            "desc": added.get("entry", {}).get("desc"),
                            **({"form": True} if option.get("form") else {})})
        if effects != before or option.get("form"):
            save_record()
            rebuild_options()
        state["current"] = {"part": part, "option": option, "phase": "roll",
                            "slot": slot, "effects_before": before,
                            "form_before": form_before}
        show(combat_prompt_screen)

    def cast_at(level):
        pending = nav["combat"]["pending"]
        if level is not None:
            set_slots_used(level, slots_used_of(level) + 1)
        do_use(pending["part"], cast_variant(pending["option"], level), level)

    def spend_points(n):
        pending = nav["combat"]["pending"]
        option = dict(pending["option"], cost=n,
                      points=False,
                      intro=f"You spend {n} point{'s' if n != 1 else ''}. "
                            + pending["option"]["intro"])
        do_use(pending["part"], option, None)

    def points_screen():
        pending = nav["combat"]["pending"]
        option = pending["option"]
        left = uses_left(option["pool"])
        out = [ft.Container(height=30),
               ft.Text(option["name"], size=28, weight=ft.FontWeight.BOLD),
               ft.Text(f"How many points do you spend? You have {left} left "
                       f"in your {option['pool']} pool.", width=FIELD_W,
                       italic=True)]
        amounts = [n for n in (1, 2, 3, 4, 5, 8, 10, 15, 20)
                   if n < left] + [left]
        for n in dict.fromkeys(amounts):
            out.append(big_button(f"{n} point{'s' if n != 1 else ''}",
                                  lambda e, n=n: spend_points(n),
                                  width=240))
        out += [ft.Container(height=6),
                big_button("Cancel", cancel_cast, width=240)]
        return out

    def cancel_cast(e=None):
        nav["combat"]["pending"] = None
        show(combat_list_screen)

    def slot_choice_screen():
        pending = nav["combat"]["pending"]
        option = pending["option"]
        info = option["spell"]
        levels = castable_levels(option, nav["sheet"]["record"])
        out = [ft.Container(height=30),
               ft.Text(f"Cast {info['name']}", size=28,
                       weight=ft.FontWeight.BOLD),
               ft.Text(f"{info['name']} is a level {info['level']} spell. "
                       "Choose which spell slot level to cast it with. A "
                       "higher slot can make it stronger.", width=FIELD_W,
                       italic=True)]
        if levels:
            for level in levels:
                total = dict((lv, t) for lv, t, _ in slot_table(
                    nav["sheet"]["record"]))[level]
                left = total - slots_used_of(level)
                out.append(big_button(
                    f"Level {level} slot ({left} left)",
                    lambda e, lv=level: cast_at(lv), width=300))
        else:
            out.append(ft.Text(
                f"You have no spell slots left at level {info['level']} or "
                "higher.", color="red", width=FIELD_W))
        out += [ft.Container(height=6),
                ft.TextButton("Cast without using a slot (a feat or feature "
                              "lets me)", on_click=lambda e: cast_at(None)),
                ft.Container(height=6),
                big_button("Cancel", cancel_cast, width=240)]
        return out

    def cancel_use(e=None):
        state = nav["combat"]
        current = state["current"]
        if not current["option"].get("free"):
            state["used"][current["part"]] = False
        key = current["option"].get("pool")
        rec = nav["sheet"]["record"]
        if key:  # give the charge back
            set_uses_used(key, rec.get("uses_used", {}).get(key, 0)
                          - current["option"].get("cost", 1))
        for extra in current["option"].get("extra_pools", []):
            set_uses_used(extra, rec.get("uses_used", {}).get(extra, 0) - 1)
        if current["option"].get("gain_pool"):
            gk = current["option"]["gain_pool"]
            set_uses_used(gk, rec.get("uses_used", {}).get(gk, 0) + 1)
        if "effects_before" in current:  # undo what the card added
            rec["effects"] = current["effects_before"]
            if current.get("form_before"):
                rec["form"] = current["form_before"]
            else:
                rec.pop("form", None)
            save_record()
            rebuild_options()
        if current.get("slot"):  # give the spell slot back
            set_slots_used(current["slot"],
                           slots_used_of(current["slot"]) - 1)
        back_to_combat()

    def set_phase(phase):
        nav["combat"]["current"]["phase"] = phase
        show(combat_prompt_screen)

    def used_action_panel(current):
        """Side card: what was used, shown on every step of the prompt."""
        option = current["option"]
        lines = [ft.Text("ACTION USED", size=11, weight=ft.FontWeight.BOLD),
                 ft.Text(option["name"], size=20, weight=ft.FontWeight.BOLD),
                 ft.Text(option["summary"], size=14, italic=True, width=340)]
        info = option.get("spell")
        if info:
            bits = ["Cantrip" if info["level"] == 0
                    else f"Level {info['level']} spell"]
            if current.get("slot"):
                bits.append(f"cast with a level {current['slot']} slot")
            lines.append(ft.Text(", ".join(bits), size=13, width=340))
        lines.append(ft.Text("Rules", size=12, weight=ft.FontWeight.BOLD))
        lines += [ft.Text(t, size=13, width=340) for t in option["detail"]]
        return ft.Container(
            content=ft.Column(lines, spacing=6), width=380, padding=14,
            border_radius=10, bgcolor="#2B2B2B")

    def combat_prompt_screen():
        current = nav["combat"]["current"]
        body = prompt_body()
        return [ft.Row([ft.Column(body, spacing=8, width=FIELD_W + 20),
                        used_action_panel(current)],
                       wrap=True, spacing=24,
                       vertical_alignment=ft.CrossAxisAlignment.START,
                       alignment=ft.MainAxisAlignment.CENTER)]

    def prompt_body():
        current = nav["combat"]["current"]
        option, phase = current["option"], current["phase"]
        out = [ft.Container(height=30),
               ft.Text(option["name"], size=28, weight=ft.FontWeight.BOLD),
               ft.Container(height=10)]
        if phase == "roll":
            out.append(ft.Text(option["intro"], size=20, width=FIELD_W))
            for line in effect_lines_for(option):
                out.append(ft.Text("• " + line, size=15, color="#FFB300",
                                   width=FIELD_W))
            nxt = (lambda e: set_phase("gate")) if option["gate"] else (
                back_to_combat)
            out += [ft.Container(height=20),
                    big_button("Continue", nxt, width=240),
                    ft.TextButton("I didn't use this", on_click=cancel_use)]
        elif phase == "gate":
            gate = option["gate"]
            out.append(ft.Text(gate["question"], size=22, width=FIELD_W))
            out += [ft.Container(height=20),
                    big_button(gate["yes"], lambda e: set_phase("damage"),
                               width=300),
                    *([big_button(gate["maybe"],
                                  lambda e: set_phase("damage"), width=300)]
                      if gate["maybe"] else []),
                    big_button(gate["no"], back_to_combat, width=300)]
        else:
            out.append(ft.Text(option["damage"], size=20, width=FIELD_W))
            for line in rider_lines(nav["sheet"]["record"],
                                    build_sheet(nav["sheet"]["record"]),
                                    option):
                out.append(ft.Text("• " + line, size=15, color="#FFB300",
                                   width=FIELD_W))
            out += [ft.Container(height=20),
                    big_button("Continue", back_to_combat, width=240)]
        return out

    def dndbeyond_screen():
        path_f = ft.TextField(label="Path to your D&D Beyond PDF",
                              width=FIELD_W,
                              value=nav.get("import_path", ""))
        note = ft.Text("", color="#E57373", width=FIELD_W)
        busy = ft.Text("", italic=True, width=FIELD_W)

        def browse(e):
            try:
                import tkinter
                from tkinter import filedialog
                root = tkinter.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                chosen = filedialog.askopenfilename(
                    title="Choose your D&D Beyond character PDF",
                    filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
                root.destroy()
            except Exception:
                note.value = ("I couldn't open a file picker here. Paste the "
                              "full path to the PDF into the box instead.")
                page.update()
                return
            if chosen:
                path_f.value = chosen
                note.value = ""
            page.update()

        def do_import(e):
            raw = (path_f.value or "").strip().strip('"').strip("'")
            nav["import_path"] = raw
            if not raw:
                note.value = "Choose or paste the PDF's path first."
                page.update()
                return
            source = Path(raw).expanduser()
            if not source.is_file():
                note.value = f"I can't find a file at: {raw}"
                page.update()
                return
            busy.value = "Reading the PDF..."
            note.value = ""
            page.update()
            try:
                record, notes = dndbeyond_import.import_pdf(source)
                SAVE_FOLDER.mkdir(parents=True, exist_ok=True)
                stem = safe_filename(record["name"])
                target, n = SAVE_FOLDER / f"{stem}.json", 2
                renamed = False
                while target.exists():
                    target = SAVE_FOLDER / f"{stem} ({n}).json"
                    n += 1
                    renamed = True
                if renamed:
                    notes.append("A character with that name already "
                                 f"existed, so this one was saved as "
                                 f"'{target.stem}'.")
                target.write_text(json.dumps(record, indent=2,
                                             ensure_ascii=False),
                                  encoding="utf-8")
            except dndbeyond_import.ImportProblem as err:
                busy.value = ""
                note.value = str(err)
                page.update()
                return
            except Exception as err:
                busy.value = ""
                note.value = ("Something unexpected went wrong reading that "
                              f"file ({type(err).__name__}: {err}).")
                page.update()
                return
            nav["import_result"] = {"record": record, "path": target,
                                    "notes": notes}
            nav["imp_done"] = set()
            nav["imp_started"] = set()
            nav["imp_total"] = 0
            if import_missing_steps():
                show(import_intro_screen)
            else:
                show(import_report_screen)

        return [ft.Container(height=40),
                ft.Text("Load from D&D Beyond", size=28,
                        weight=ft.FontWeight.BOLD),
                ft.Text("On D&D Beyond, open your character and export it "
                        "as a PDF (the standard character sheet). Then pick "
                        "that PDF here and a character is made from it, "
                        "ready to open. It is saved with your other "
                        "characters.", italic=True, width=FIELD_W),
                ft.Container(height=10),
                path_f,
                ft.Row([PrimaryButton("Browse...", on_click=browse,
                                      width=160, height=44),
                        PrimaryButton("Import character", on_click=do_import,
                                      width=220, height=44)],
                       wrap=True, spacing=10),
                busy, note,
                ft.Text("Reading PDFs uses the free add-on 'pypdf'. If it "
                        "is missing you will be told; install it with:  "
                        "pip install pypdf", size=12, italic=True,
                        width=FIELD_W),
                ft.Container(height=10),
                big_button("Back", lambda e: show(start_screen))]

    # ---- asking for what the PDF could not tell us ----
    def import_load():
        """Put the imported character into the wizard's working state, so the
        creation screens can be reused to ask the missing questions."""
        record = nav["import_result"]["record"]
        if data.get("_import_for") is not record:
            data.clear()
            data.update(copy.deepcopy(record))
            data["_import_for"] = record

    # The PDF already lists skills, so we don't ask where they came from. What
    # we do ask is what changes attacks, damage and spells.
    IMPORT_SKIP_SPECIES = ("keen_senses", "skill", "size", "origin_feat")
    IMPORT_SKIP_FEATS = ("Crafter", "Musician", "Skilled", "Keen Mind",
                         "Observant", "Skill Expert", "Boon of Skill",
                         "Boon of Energy Resistance")
    IMPORT_SKIP_SPECS = ("skills", "skill_tool", "tools", "languages",
                         "expertise")

    def import_missing_steps():
        """[(id, step builder)] for everything still unanswered, in order.
        Worked out again after every answer, because a subclass changes
        which other questions apply."""
        result = nav["import_result"]
        import_load()
        cls = data.get("class")
        if cls not in GENERIC_CLASSES or not data.get("level"):
            return []
        done, started = nav["imp_done"], nav["imp_started"]
        level = data["level"]
        picked = cc()
        out = []

        def add(key, builders, absent):
            if not (absent or key in started):
                return
            for i, builder in enumerate(builders):
                sid = f"{key}#{i}"
                if sid not in done:
                    out.append((sid, key, builder))

        def spec_missing(spec):
            key, kind = spec["key"], spec["type"]
            if kind in IMPORT_SKIP_SPECS:
                return False  # skills and tools come from the PDF
            if kind == "fighting_style":
                return key not in picked.get("fighting_styles", {})
            if kind == "invocations":
                return "invocations" not in picked
            if kind == "arcanum":
                return not picked.get("arcanum")
            value = picked.get(key)
            return value is None or value == [] or value == ""

        # Species traits and feats come first: they are easy to get wrong
        # and change real numbers, so the person should check D&D Beyond.
        if SPECIES_DATA.get(data.get("species")):
            for choice in species_applicable():
                if choice["key"] in IMPORT_SKIP_SPECIES:
                    continue  # skills, size and feat names come from the PDF
                if not species_choices().get(choice["key"]):
                    add("species:" + choice["key"],
                        [lambda c=choice: species_choice_step(c)], True)
        for slot, rec in active_feat_records():
            feat = FEATS.get(rec.get("feat"))
            if not feat:
                continue
            rec.setdefault("choices", {})
            for choice in feat.get("choices", []):
                if choice["key"] in rec.get("fixed", []) \
                        or rec["feat"] in IMPORT_SKIP_FEATS \
                        or choice["type"] == "skills_or_tools":
                    continue
                value = rec["choices"].get(choice["key"])
                count = choice.get("count")
                wrong = (isinstance(value, list) and isinstance(count, int)
                         and choice["type"] in ("multi", "spells")
                         and len(value) != count)
                if value in (None, "", [], {}) or wrong:
                    add(f"feat:{slot}:{choice['key']}",
                        [lambda s_=slot, c=choice: feat_choice_step(s_, c)],
                        True)
        if level >= SUBCLASS_LEVEL:
            add("subclass", [g_subclass_step], not picked.get("subclass"))
        specs = g_specs()
        later = ("expertise", "beasts")

        def spec_group(spec):
            if spec["type"] == "fighting_style":
                return [lambda sp=spec: g_fighting_style_step(sp)]
            return g_spec_steps(spec)

        for spec in specs:
            if not spec.get("sub") and not spec.get("after_cantrips") \
                    and spec["type"] not in later + ("arcanum",):
                add(spec["key"], spec_group(spec), spec_missing(spec))
        for spec in specs:
            if spec.get("sub") and spec["type"] not in later:
                add(spec["key"], spec_group(spec), spec_missing(spec))
        for spec in specs:
            if spec["type"] in later:
                add(spec["key"], spec_group(spec), spec_missing(spec))
        prof = g_profile()
        if prof and prof["cantrips"]:
            add("cantrips", [g_cantrips_step], not picked.get("cantrips"))
        for spec in specs:
            if spec.get("after_cantrips"):
                add(spec["key"], spec_group(spec), spec_missing(spec))
        if prof and prof["prepared"]:
            if prof["kind"] == "wizard":
                add("spellbook", [g_spellbook_step],
                    not picked.get("spellbook"))
            add("prepared_spells", [g_prepared_step],
                not picked.get("prepared_spells"))
        for spec in specs:
            if spec["type"] == "arcanum":
                add(spec["key"], spec_group(spec), spec_missing(spec))
        return out

    def import_intro_screen():
        steps = import_missing_steps()
        nav["imp_total"] = len(steps)
        return [ft.Container(height=40),
                ft.Text("We are just missing a few more things",
                        size=28, weight=ft.FontWeight.BOLD, width=FIELD_W),
                ft.Text("Your D&D Beyond sheet doesn't list every choice "
                        "that change your attacks and spells (things like "
                        "Magic Initiate's spellcasting ability, Wild Shape "
                        "forms, maneuvers, invocations or prepared spells). "
                        "Skills are taken straight from the sheet. If you "
                        "aren't sure of an answer, check it on D&D Beyond "
                        "first.", width=FIELD_W),
                ft.Text(f"About {len(steps)} screen"
                        f"{'s' if len(steps) != 1 else ''} to go.",
                        italic=True, width=FIELD_W),
                ft.Container(height=10),
                big_button("Let's fill them in",
                           lambda e: show(import_ask_screen), width=300),
                big_button("Skip for now",
                           lambda e: import_finish(), width=300)]

    def import_finish():
        """Save what was answered and go to the report."""
        result = nav["import_result"]
        record = result["record"]
        import_load()
        if data.get("class_choices") is not None:
            record["class_choices"] = data["class_choices"]
        try:
            if data.get("species_choices") is not None:
                record["species_choices"] = data["species_choices"]
                facts = species_summary()
                if facts:
                    record["species_details"] = {
                        "size": facts["size"], "speed": facts["speed"],
                        "cantrips": facts["cantrips"],
                        "spells": facts["spells"], "traits": facts["traits"]}
            if data.get("background_tool"):
                record["background_tool"] = data["background_tool"]
            if data.get("feat_slots") is not None:
                record["feat_slots"] = data["feat_slots"]
            feats = record.setdefault("feats", [])
            for slot, rec in active_feat_records():
                entry = next((f for f in feats if f.get("feat") == rec["feat"]
                              and f.get("source") == slot_label(slot)), None) \
                    or next((f for f in feats if f.get("feat") == rec["feat"]),
                            None)
                if entry is None:
                    entry = {"source": slot_label(slot), "feat": rec["feat"],
                             "ability_increase": rec.get("abilities", [])}
                    feats.append(entry)
                entry["choices"] = rec.get("choices", {})
            record["feat_spells"] = feat_spell_sources()
        except Exception:
            pass
        if data.get("class") in GENERIC_CLASSES and data.get("level"):
            try:
                record.update(g_record_extras())
                record["always_prepared_spells"] = g_always()
            except Exception:
                pass
        left = import_missing_steps()
        if not left:
            result["notes"] = [
                n for n in result["notes"]
                if not n.startswith(("Choices I couldn't read",
                                     "Species choice",
                                     "Magic Initiate's spellcasting"))
                and "whole class spell list" not in n]
        try:
            Path(result["path"]).write_text(
                json.dumps(record, indent=2, ensure_ascii=False),
                encoding="utf-8")
        except OSError:
            result["notes"].append("I couldn't save your answers to the "
                                   "character file.")
        data.clear()
        show(import_report_screen)

    def import_ask_screen():
        steps = import_missing_steps()
        if not steps:
            import_finish()
            return [ft.Text("Saving...")]
        sid, key, builder = steps[0]
        nav["imp_started"].add(key)
        total = max(nav.get("imp_total", 0), len(nav["imp_done"]) + len(steps))
        nav["imp_total"] = total
        number = len(nav["imp_done"]) + 1
        title, subtitle, controls, collect = builder()
        error_text = ft.Text("", color="red", width=FIELD_W)

        def go_next(e):
            error = collect()
            if error:
                error_text.value = error
                page.update()
                return
            nav["imp_done"].add(sid)
            if import_missing_steps():
                show(import_ask_screen)
            else:
                import_finish()

        return [
            ft.Text(f"Missing information {min(number, total)} of {total}",
                    italic=True),
            ft.ProgressBar(value=min(number, total) / max(total, 1),
                           width=FIELD_W),
            ft.Container(height=10),
            ft.Text(title, size=28, weight=ft.FontWeight.BOLD, width=FIELD_W),
            ft.Text(subtitle, italic=True, width=FIELD_W),
            ft.Text("Your D&D Beyond PDF doesn't say what you picked here. "
                    "If you aren't sure, check your character on D&D "
                    "Beyond before you answer.", size=13, color="#FFB74D",
                    width=FIELD_W),
            ft.Container(height=10),
            *controls,
            error_text,
            ft.Row([big_button("Skip the rest", lambda e: import_finish(),
                               width=190),
                    big_button("Next", go_next, width=190)],
                   alignment=ft.MainAxisAlignment.CENTER, wrap=True),
        ]

    def import_report_screen():
        result = nav["import_result"]
        record, notes = result["record"], result["notes"]
        sheet = build_sheet(record)
        lines = [f"{headline(record)}",
                 f"Armor Class {sheet['ac']}, Proficiency {signed(sheet['prof'])}",
                 f"{len(record.get('inventory', []))} inventory items, "
                 f"{len(record.get('feats', []))} feats"]
        out = [ft.Container(height=40),
               ft.Text(f"Imported {record['name']}", size=28,
                       weight=ft.FontWeight.BOLD)]
        out += [ft.Text(t, width=FIELD_W) for t in lines]
        out.append(ft.Container(height=8))
        if notes:
            out.append(ft.Text("Please check", size=18,
                               weight=ft.FontWeight.BOLD))
            out += [ft.Text(f"- {t}", size=13, width=FIELD_W) for t in notes]
        out.append(ft.Container(height=14))
        out.append(big_button("Open the character",
                              lambda e: open_sheet(record, result["path"]),
                              width=300))
        out.append(big_button("Back to the start",
                              lambda e: show(start_screen), width=300))
        return out

    # ======================================================================
    # CHARACTER CREATION STEPS
    # Each step returns (title, subtitle, controls, collect).
    # collect() stores what was entered into `data` and returns an error
    # message if something required is missing (otherwise None).
    # ======================================================================

    def make_dropdown(label, options, value=None):
        dd = ft.Dropdown(label=label, width=FIELD_W,
                         options=[Option(o) for o in options])
        dd.value = value or None
        return dd

    # ---- 1. Name ----
    def step_name():
        field = ft.TextField(label="Character name *", width=FIELD_W,
                             value=data.get("name", ""))

        def collect():
            data["name"] = (field.value or "").strip()
            return None if data["name"] else "Please enter a name."

        return ("What's your character's name?",
                "Not sure yet? Pick something fun for now.",
                [field], collect)

    # ---- generic "pick one from a list" step ----
    def choice_step(key, title, subtitle, label, options, blurbs=None):
        dd = make_dropdown(f"{label} *", options, data.get(key))
        blurb = ft.Text((blurbs or {}).get(dd.value, ""), italic=True)

        if blurbs:
            def changed(e):
                blurb.value = blurbs.get(dd.value, "")
                page.update()
            on_pick(dd, changed)

        def collect():
            data[key] = dd.value
            return None if dd.value else f"Please choose a {label.lower()}."

        return title, subtitle, [dd, blurb], collect

    # ---- 2. Class ----
    def step_class():
        title, subtitle, controls, base_collect = choice_step(
            "class", "Choose Your Class",
            "Your class is your character's job and fighting style.",
            "Class", list(CLASSES),
            blurbs={name: info[1] for name, info in CLASSES.items()},
        )
        previous = data.get("class")

        def collect():
            error = base_collect()
            if data.get("class") != previous:
                # Choices made for the old class no longer apply.
                data.pop("class_choices", None)
            return error

        return title, subtitle, controls, collect

    # ---- 3. Level ----
    def step_level():
        current = data.get("level")
        dd = make_dropdown("Level *", [str(n) for n in range(1, 21)],
                           str(current) if current else None)
        note = ft.Text("", italic=True, width=FIELD_W)
        if data.get("class") not in BUILT_CLASSES:
            note.value = (f"Heads up: the level-specific choices for the "
                          f"{data.get('class')} (spells, subclass and so on) "
                          "aren't available because classes.json is missing.")

        def collect():
            level = whole_number(dd.value, 1, 20)
            if level is None:
                return "Please choose a level."
            if level != data.get("level"):
                # Anything that depends on the level has to be chosen again.
                for key in list(cc()):
                    if key in LEVEL_DEPENDENT_CHOICES or key.startswith(
                            ("expertise_", "languages_")):
                        cc().pop(key, None)
            data["level"] = level
            return None

        return ("What level is your character?",
                "Level 1 is a brand new character. Higher levels ask for "
                "more choices.",
                [dd, note], collect)

    # ======================================================================
    # FEATS
    # A "slot" is one place a feat comes from: "background", "human"
    # (Versatile), "asi4"/"asi8"/... (level-up) or "boon" (Epic Boon).
    # Each slot's record is {"feat": name, "choices": {...}, "fixed": [...]}.
    # ======================================================================

    def slot_label(slot):
        if slot.startswith("asi"):
            return f"Level {slot[3:]} feat"
        if slot.startswith("fs"):
            return (slot_record(slot) or {}).get("label", "Fighting Style feat")
        if slot.startswith("lesson"):
            return "Lessons of the First Ones (Origin feat)"
        return {"background": "Background feat",
                "human": "Versatile feat (Human)",
                "boon": "Epic Boon"}[slot]

    def slot_record(slot):
        if slot in ("background", "human"):
            return data.get("feat_slots", {}).get(slot)
        if slot == "boon":
            return cc().get("epic_boon_rec")
        if slot.startswith("fs"):
            return cc().get("fighting_styles", {}).get(slot)
        if slot.startswith("lesson"):
            return cc().get("extra_feats", {}).get(slot)
        entry = cc().get("asi", {}).get(slot[3:])
        return entry if entry and entry.get("type") == "feat" else None

    def set_slot_record(slot, rec):
        slots = data.setdefault("feat_slots", {})
        if rec is None:
            slots.pop(slot, None)
        else:
            slots[slot] = rec

    def slot_level(slot):
        if slot.startswith("asi"):
            return int(slot[3:])
        if slot.startswith("fs"):
            return int(slot[2:])
        if slot.startswith("lesson"):
            return 2
        return EPIC_BOON_LEVEL if slot == "boon" else 1

    def active_feat_records():
        """[(slot, record)] for every feat the character has right now."""
        out = []
        level = data.get("level", 1)
        for slot in ("background", "human"):
            rec = slot_record(slot)
            if rec and rec.get("feat") and (
                    slot != "human" or data.get("species") == "Human"):
                out.append((slot, rec))
        if is_generic():
            for spec in decisions_for(data["class"], g_sub(), level):
                if spec["type"] == "fighting_style":
                    rec = slot_record(spec["key"])
                    if rec and rec.get("feat"):
                        out.append((spec["key"], rec))
            for slot in sorted(cc().get("extra_feats", {})):
                rec = slot_record(slot)
                if rec and rec.get("feat") and slot in g_lesson_slots():
                    out.append((slot, rec))
        if data.get("class") in BUILT_CLASSES:
            for lv in sorted(int(k) for k in cc().get("asi", {})):
                if lv <= level:
                    rec = slot_record(f"asi{lv}")
                    if rec and rec.get("feat"):
                        out.append((f"asi{lv}", rec))
            if level >= EPIC_BOON_LEVEL:
                rec = slot_record("boon")
                if rec and rec.get("feat"):
                    out.append(("boon", rec))
        return out

    def taken_feats(exclude=None):
        return [rec["feat"] for slot, rec in active_feat_records()
                if slot != exclude]

    def character_capabilities(exclude=None):
        """Training and features used by feat prerequisites."""
        caps = set()
        if is_generic():
            caps |= class_capabilities(data["class"], g_sub(), data["level"],
                                       g_order())
        for slot, rec in active_feat_records():
            if slot != exclude:
                caps.update(FEATS.get(rec["feat"], {}).get("grants", {})
                            .get("training", []))
        return caps

    def feat_eligible(name, level, scores, taken, caps):
        """Does the character qualify for this feat (and can they take it)?"""
        feat = FEATS[name]
        if name in taken and not feat.get("repeatable_flag"):
            return False
        pre = feat.get("prerequisite") or {}
        if level < pre.get("level", 0):
            return False
        ability = pre.get("ability")
        if ability and not any(scores.get(a, 0) >= ability["minimum"]
                               for a in ability["any_of"]):
            return False
        if any(req not in caps for req in pre.get("requires", [])):
            return False
        inc = feat.get("ability_increase")
        if inc and not any(scores.get(a, 10) < inc["maximum"]
                           for a in inc["options"]):
            return False
        return True

    def feat_ability_options(name, scores):
        """Abilities this feat may raise (not already at its maximum)."""
        inc = FEATS.get(name, {}).get("ability_increase")
        if not inc:
            return []
        options = [a for a in inc["options"]
                   if scores.get(a, 10) < inc["maximum"]]
        if name == "Resilient":  # must lack that saving throw proficiency
            options = [a for a in options
                       if a not in CLASS_SAVES.get(data.get("class"), [])]
        return options

    def feat_panel_controls(name):
        feat = FEATS[name]
        width = FIELD_W - 30
        pre = feat.get("prerequisite")
        head = f"{feat['category']} feat"
        if pre:
            head += f" (needs: {pre['text']})"
        out = [ft.Text(head, italic=True, width=width)]
        for paragraph in feat["description"]:
            out.append(ft.Text(paragraph, width=width))
        for benefit in feat["benefits"]:
            out.append(ft.Text(benefit["name"], weight=ft.FontWeight.BOLD,
                               width=width))
            for line in benefit["text"]:
                out.append(ft.Text(line, width=width))
        for table in feat.get("tables", []):
            if table.get("title"):
                out.append(ft.Text(table["title"], weight=ft.FontWeight.BOLD,
                                   width=width))
            out.append(ft.Text(" | ".join(table["columns"]), width=width,
                               weight=ft.FontWeight.W_500))
            for row in table["rows"]:
                out.append(ft.Text(" | ".join(row), width=width))
        if feat.get("repeatable"):
            out.append(ft.Text("Repeatable. " + feat["repeatable"],
                               italic=True, width=width))
        return out

    def feat_info(name):
        """(summary, builder) for the Details button, or None."""
        feat = FEATS.get(name)
        if not feat:
            return None
        pre = feat.get("prerequisite")
        summary = f"{feat['category']} feat"
        if pre:
            summary += f" | needs {pre['text']}"
        return summary, (lambda: feat_panel_controls(name))

    def feat_block(name, width=None):
        """A feat's name with a Details button (empty list if unknown)."""
        if not name or name not in FEATS:
            return []
        return [with_details(ft.Text(name, size=18, weight=ft.FontWeight.BOLD,
                                     width=width),
                             feat_info(name))]

    def feat_spell_sources(exclude=None):
        """{spell: 'your X feat'} for every spell your feats give you."""
        out = {}
        for slot, rec in active_feat_records():
            if slot == exclude:
                continue
            feat = FEATS.get(rec["feat"], {})
            label = f"your {rec['feat']} feat"
            if rec["feat"] == "Magic Initiate" and rec["choices"].get("list"):
                label = f"your Magic Initiate ({rec['choices']['list']}) feat"
            grants = feat.get("grants", {})
            for name in grants.get("spells", []) + grants.get("cantrips", []):
                out.setdefault(name, label)
            for key in ("cantrips", "spell", "spells"):
                value = rec.get("choices", {}).get(key)
                names = value if isinstance(value, list) else (
                    [value] if isinstance(value, str) else [])
                for name in names:
                    out.setdefault(name, label)
        return out

    def known_spell_notes(exclude=None, include_class=False):
        """{spell: red warning} for spells you already have from elsewhere."""
        sources = {}
        facts = species_summary()
        if facts:
            sources.update(facts["sources"])
        for name, source in feat_spell_sources(exclude).items():
            sources.setdefault(name, source)
        if include_class and is_generic():
            for name, source in g_spell_sources().items():
                sources.setdefault(name, source)
        return {name: (f"You already have this spell from {source}, so you "
                       "don't need to choose it.")
                for name, source in sources.items()}

    def feat_choice_steps(slot):
        """The follow-up screens for the feat in this slot (if any)."""
        rec = slot_record(slot)
        feat = FEATS.get(rec["feat"]) if rec and rec.get("feat") else None
        if not feat or (slot == "human" and data.get("species") != "Human"):
            return []
        rec.setdefault("choices", {})
        return [lambda c=choice, s=slot: feat_choice_step(s, c)
                for choice in feat.get("choices", [])
                if choice["key"] not in rec.get("fixed", [])]

    def feat_choice_step(slot, choice):
        rec = slot_record(slot)
        choices = rec.setdefault("choices", {})
        feat_name = rec["feat"]
        key = choice["key"]
        saved = choices.get(key)
        level = slot_level(slot)
        title = f"{feat_name}: {choice['title']}"
        subtitle = choice["subtitle"]

        def store(value):
            if choices.get(key) != value:
                for other in FEATS[feat_name]["choices"]:
                    if other.get("depends_on") == key:
                        choices.pop(other["key"], None)
            choices[key] = value

        kind = choice["type"]
        if kind == "dropdown":
            dd = make_dropdown(f"{choice['label']} *", choice["options"], saved)

            def collect():
                if not dd.value:
                    return f"Please choose a {choice['label'].lower()}."
                store(dd.value)
                return None

            return title, subtitle, [dd], collect

        if kind == "multi":
            count = choice["count"]
            controls, chosen = multi_pick([(None, choice["options"])], saved,
                                          count)

            def collect():
                picked = chosen()
                if len(picked) != count:
                    return f"Choose exactly {count} (you have {len(picked)})."
                store(picked)
                return None

            return title, subtitle, controls, collect

        if kind == "spells":
            count = choice.get("count") or prof_bonus(level)
            names = []
            for name, info in SPELLS.items():
                if info["level"] != choice["level"]:
                    continue
                if choice.get("list_from") and choices.get(
                        choice["list_from"]) not in info["classes"]:
                    continue
                if choice.get("schools") and info["school"] not in choice["schools"]:
                    continue
                if choice.get("ritual") and "Ritual" not in info["casting_time"]:
                    continue
                names.append(name)
            names.sort()
            controls, chosen = multi_pick(
                [(None, names)], saved, count, details=spell_info,
                role_of=spell_role,
                notes=known_spell_notes(exclude=slot, include_class=True))

            def collect():
                picked = chosen()
                if len(picked) != count:
                    return (f"Choose exactly {count} "
                            f"(you have {len(picked)}).")
                store(picked)
                return None

            return title, subtitle, controls, collect

        if kind == "skills_or_tools":
            count = choice["count"]
            old = saved if isinstance(saved, dict) else {}
            controls, chosen = multi_pick([("Skills", choice["options"])],
                                          old.get("skills"), count)
            box = ft.TextField(label="Tools (one per line)", width=FIELD_W,
                               multiline=True, min_lines=2, max_lines=5,
                               value="\n".join(old.get("tools", [])))

            def collect():
                tools = []
                for line in (box.value or "").splitlines():
                    name = line.strip()
                    if name and name.lower() not in [t.lower() for t in tools]:
                        tools.append(name)
                picked = chosen()
                store({"skills": picked, "tools": tools})
                total = len(picked) + len(tools)
                if total != count:
                    return (f"Choose {count} in total: skills ticked plus "
                            f"tools typed (you have {total}).")
                return None

            return title, subtitle, controls + [box], collect

        box = ft.TextField(label=f"{choice['label']} *", width=FIELD_W,
                           value=saved or "")

        def collect():
            text = (box.value or "").strip()
            if not text:
                return f"Please enter a {choice['label'].lower()}."
            store(text)
            return None

        return title, subtitle, [box], collect

    def feat_summary(rec):
        parts = []
        if rec.get("abilities"):
            parts.append("+1 " + ", ".join(rec["abilities"]))
        for key, value in rec.get("choices", {}).items():
            if isinstance(value, dict):
                value = ", ".join(value.get("skills", []) + value.get("tools", []))
            elif isinstance(value, list):
                value = ", ".join(value)
            parts.append(f"{key.replace('_', ' ')}: {value}")
        return rec["feat"] + (f" ({'; '.join(parts)})" if parts else "")

    # ---- 3. Origin: species ----
    def trait_info(trait):
        """(summary, builder) so a trait can use the Details button."""
        first = trait["text"][0]
        summary = first if len(first) < 90 else first[:87].rstrip() + "..."
        width = FIELD_W - 30
        return summary, (lambda: [ft.Text(line, width=width)
                                  for line in trait["text"]])

    def species_panel(name):
        """What the chosen species gives you, one Details button per trait."""
        info = SPECIES_DATA.get(name)
        if not info:
            return []
        out = [ft.Text(f"{info['blurb']}", italic=True, width=FIELD_W),
               ft.Text(f"Creature type: {info['creature_type']}", width=FIELD_W),
               ft.Text(f"Size: {info['size']}", width=FIELD_W),
               ft.Text(f"Speed: {info['speed']} feet", width=FIELD_W),
               ft.Text("Traits", size=18, weight=ft.FontWeight.BOLD)]
        for trait in info["traits"]:
            out.append(with_details(
                ft.Text(trait["name"], weight=ft.FontWeight.W_500),
                trait_info(trait)))
        return out

    def species_choices():
        return data.setdefault("species_choices", {})

    def species_applicable():
        """The creation choices that apply to the species picked so far."""
        info = SPECIES_DATA.get(data.get("species"), {})
        picked = species_choices()
        return [c for c in info.get("choices", [])
                if all(picked.get(k) == v for k, v in c.get("when", {}).items())]

    def step_species():
        dd = make_dropdown("Species *", SPECIES, data.get("species"))
        panel = ft.Column(species_panel(dd.value), spacing=4)
        previous = data.get("species")

        def changed(e):
            panel.controls = species_panel(dd.value)
            page.update()

        on_pick(dd, changed)

        def collect():
            data["species"] = dd.value
            if dd.value != previous:
                data.pop("species_choices", None)  # they belonged to the old one
                data.get("feat_slots", {}).pop("human", None)
            return None if dd.value else "Please choose a species."

        return ("Origin: Choose Your Species",
                "Where your character comes from. Pick one to see what it "
                "gives you; tap Details on a trait to read it in full.",
                [dd, panel], collect)

    def species_choice_step(choice):
        key = choice["key"]
        saved = species_choices().get(key)

        def store(value):
            if species_choices().get(key) != value:
                # choices that only apply to the old answer no longer count
                for other in SPECIES_DATA[data["species"]]["choices"]:
                    if key in other.get("when", {}):
                        species_choices().pop(other["key"], None)
            species_choices()[key] = value

        if choice["type"] == "cards":
            options = [(o["name"], o["name"], o["lines"])
                       for o in choice["options"]]
            cards, selected = card_picker(options, saved)

            def collect():
                if selected["id"] is None:
                    return "Please tap one of the options."
                store(selected["id"])
                return None

            return choice["title"], choice["subtitle"], cards, collect

        if choice["type"] == "origin_feat":
            names = (sorted(n for n, f in FEATS.items()
                            if f["category"] == "Origin")
                     if FEATS else ["Skilled"])
            dd = make_dropdown("Origin feat *", names, saved)
            panel = ft.Column(feat_block(dd.value), spacing=4)

            def changed(e):
                panel.controls = feat_block(dd.value)
                page.update()

            on_pick(dd, changed)

            def collect():
                if not dd.value:
                    return "Please choose an origin feat."
                background = slot_record("background")
                if (background and background["feat"] == dd.value
                        and not FEATS.get(dd.value, {}).get("repeatable_flag")):
                    return (f"Your background already gives you {dd.value}, "
                            "and you can't take it twice. Pick another.")
                store(dd.value)
                human = slot_record("human")
                if not human or human.get("feat") != dd.value:
                    set_slot_record("human", {"feat": dd.value, "choices": {},
                                              "fixed": []})
                return None

            return choice["title"], choice["subtitle"], [dd, panel], collect

        if choice["type"] == "wizard_cantrip":
            names = sorted(n for n, i in SPELLS.items()
                           if i["level"] == 0 and "Wizard" in i["classes"])
            if not names:
                names = [choice["default"]]
            controls, chosen = multi_pick(
                [(None, names)], [saved or choice["default"]], 1,
                details=spell_info, role_of=spell_role)

            def collect():
                picked = chosen()
                if len(picked) != 1:
                    return "Choose exactly 1 cantrip."
                store(picked[0])
                return None

            return choice["title"], choice["subtitle"], controls, collect

        dd = make_dropdown(f"{choice['label']} *", choice["options"], saved)

        def collect():
            if not dd.value:
                return f"Please choose a {choice['label'].lower()}."
            store(dd.value)
            return None

        return choice["title"], choice["subtitle"], [dd], collect

    def species_steps():
        if not SPECIES_DATA.get(data.get("species")):
            return []
        return [lambda c=c: species_choice_step(c)
                for c in species_applicable()]

    def species_summary():
        """Review lines and saved facts worked out from the species choices."""
        info = SPECIES_DATA.get(data.get("species"))
        if not info:
            return None
        level = data.get("level", 1)
        picked = {c["key"]: species_choices().get(c["key"])
                  for c in species_applicable()}
        options = {}
        for c in species_applicable():
            for o in c.get("options", []):
                if isinstance(o, dict) and o["name"] == picked.get(c["key"]):
                    options[c["key"]] = o
        size = picked.get("size") or info["size"].split()[0]
        speed = info["speed"]
        cantrips = []
        sources = {}  # spell name -> where you got it

        def add_cantrip(name, source):
            if name not in cantrips:
                cantrips.append(name)
            sources.setdefault(name, source)

        for entry in info.get("always_cantrips", []):
            add_cantrip(entry["name"],
                        f"your {data['species']} {entry['source']}")
        spells = []
        labels = {"lineage": "lineage", "legacy": "fiendish legacy"}
        for key, o in options.items():
            speed = o.get("speed", speed)
            origin = (f"your {data['species']} {labels.get(key, key)} "
                      f"({o['name']})")
            for name in o.get("cantrips", []):
                add_cantrip(name, origin)
            for gained, name in sorted(o.get("spells", {}).items(),
                                       key=lambda item: int(item[0])):
                if int(gained) <= level:
                    spells.append(name)
                    sources.setdefault(name, origin)
        if picked.get("cantrip"):  # High Elf swaps Prestidigitation
            swapped = picked["cantrip"]
            cantrips = [swapped if n == "Prestidigitation" else n
                        for n in cantrips]
            if swapped != "Prestidigitation":
                sources.pop("Prestidigitation", None)
                sources[swapped] = sources.get(swapped) or (
                    f"your {data['species']} lineage "
                    f"({options['lineage']['name']})")
        return {"size": size, "speed": speed, "choices": picked,
                "cantrips": cantrips, "spells": spells, "sources": sources,
                "traits": [t["name"] for t in info["traits"]]}

    # ---- 4. Origin: background (it gives you an Origin feat) ----
    def background_feat(name):
        feat_name, preset = BACKGROUND_ORIGIN_FEAT.get(name, (None, None))
        return (feat_name, preset) if feat_name in FEATS else (None, None)

    def background_panel(name):
        feat_name, preset = background_feat(name)
        if not feat_name:
            return []
        label = feat_name + (f" ({preset['list']})" if preset else "")
        return [ft.Text(f"This background gives you the {label} feat.",
                        italic=True, width=FIELD_W),
                *feat_block(feat_name)]

    def step_background():
        dd = make_dropdown("Background *", BACKGROUNDS, data.get("background"))
        panel = ft.Column(background_panel(dd.value), spacing=4)
        previous = data.get("background")

        def changed(e):
            panel.controls = background_panel(dd.value)
            page.update()

        on_pick(dd, changed)

        def collect():
            data["background"] = dd.value
            if not dd.value:
                return "Please choose a background."
            feat_name, preset = background_feat(dd.value)
            if not feat_name:
                set_slot_record("background", None)
                return None
            rec = slot_record("background")
            if dd.value != previous or not rec or rec.get("feat") != feat_name:
                set_slot_record("background", {
                    "feat": feat_name, "choices": dict(preset or {}),
                    "fixed": list(preset or {})})
            human = slot_record("human")
            if (human and data.get("species") == "Human"
                    and human["feat"] == feat_name
                    and not FEATS[feat_name].get("repeatable_flag")):
                return (f"This background gives you {feat_name}, which your "
                        "Human Versatile feat already is. Go back and choose "
                        "a different Versatile feat, or pick another "
                        "background.")
            return None

        return ("Origin: Choose Your Background",
                "What your character did before becoming an adventurer. "
                "Every background gives you an Origin feat.",
                [dd, panel], collect)

    # ---- background: ability bonus and tool ----
    BONUS_MODES = ["+2 to one ability and +1 to another",
                   "+1 to all three"]

    def step_background_bonus():
        info = bg_info()
        names = info["abilities"] if info else [a for _, a in ABILITIES]
        saved = data.get("background_bonus") or {}
        two = [a for a, v in saved.items() if v == 2]
        one = [a for a, v in saved.items() if v == 1]
        mode = None
        if len(saved) == 3:
            mode = BONUS_MODES[1]
        elif saved:
            mode = BONUS_MODES[0]
        mode_dd = make_dropdown("How do you want to split it? *", BONUS_MODES, mode)
        two_dd = make_dropdown("Ability that gets +2 *", names,
                               two[0] if two and two[0] in names else None)
        one_dd = make_dropdown("Ability that gets +1 *", names,
                               one[0] if one and one[0] in names else None)
        pair = ft.Column([two_dd, one_dd])
        pair.visible = mode != BONUS_MODES[1]

        def changed(e):
            pair.visible = mode_dd.value != BONUS_MODES[1]
            page.update()

        on_pick(mode_dd, changed)
        base = data.get("ability_scores", {})

        def collect():
            if not mode_dd.value:
                return "Please choose how to split the bonus."
            if mode_dd.value == BONUS_MODES[1]:
                bonus = {a: 1 for a in names}
            else:
                if not two_dd.value or not one_dd.value:
                    return "Choose the +2 ability and the +1 ability."
                if two_dd.value == one_dd.value:
                    return "Pick two different abilities."
                bonus = {two_dd.value: 2, one_dd.value: 1}
            over = [a for a, v in bonus.items() if base.get(a, 0) + v > 20]
            if over:
                return f"That would take {', '.join(over)} above 20."
            data["background_bonus"] = bonus
            return None

        return ("Background Ability Bonus",
                f"Your {data.get('background', 'background')} background "
                f"lets you raise {', '.join(names)}: either +2 to one and "
                "+1 to another, or +1 to all three.",
                [mode_dd, pair], collect)

    def background_needs_tool():
        info = bg_info()
        return bool(info and info.get("tool_choice"))

    def step_background_tool():
        info = bg_info()
        kind = info["tool_choice"]
        options = {"Artisan's Tools": ARTISAN_TOOLS,
                   "Musical Instrument": MUSICAL_INSTRUMENTS,
                   "Gaming Set": GAMING_SETS}[kind]
        saved = data.get("background_tool")
        dd = make_dropdown(f"{kind} *", options,
                           saved if saved in options else None)

        def collect():
            if not dd.value:
                return f"Please choose a {kind}."
            data["background_tool"] = dd.value
            return None

        return ("Background Tool Proficiency",
                f"Your background trains you with one kind of {kind}. "
                "It is also the one in your starting equipment.",
                [dd], collect)

    # ---- 5. Ability scores ----
    def step_abilities():
        saved = data.get("ability_scores", {})
        fields = {}
        mod_texts = {}

        def update_mods(e=None):
            for abbr, field in fields.items():
                score = whole_number(field.value, 1, 30)
                mod_texts[abbr].value = (
                    signed(modifier(score)) if score is not None else "-")
            page.update()

        cards = []
        for full_name, abbr in ABILITIES:
            field = number_field(
                None, value=str(saved[abbr]) if abbr in saved else "",
                width=90, text_align=ft.TextAlign.CENTER, hint_text="1-30",
            )
            field.on_change = update_mods
            start = saved.get(abbr)
            mod_text = ft.Text(
                signed(modifier(start)) if start is not None else "-",
                size=24, weight=ft.FontWeight.BOLD)
            fields[abbr] = field
            mod_texts[abbr] = mod_text
            cards.append(ft.Card(content=ft.Container(
                padding=12,
                content=ft.Column(
                    [ft.Text(full_name), field, mod_text],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=6,
                ),
            )))

        def collect():
            scores = {}
            missing = []
            for full_name, abbr in ABILITIES:
                score = whole_number(fields[abbr].value, 1, 30)
                if score is None:
                    missing.append(full_name)
                else:
                    scores[abbr] = score
            data["ability_scores"] = scores
            if missing:
                return ("Enter a whole number from 1 to 30 for: "
                        + ", ".join(missing) + ".")
            return None

        return ("Set Your Ability Scores",
                "All six are required. Standard array: 15, 14, 13, 12, 10, 8 "
                "(one per ability). Enter your starting scores. Your "
                "Background's bonus is added on the next screen, and "
                "level-up improvements come later.",
                [ft.Row(cards, wrap=True, alignment=ft.MainAxisAlignment.CENTER)],
                collect)

    # ======================================================================
    # CLASS CHOICES: helpers shared by the class-specific steps
    # ======================================================================

    # Choices that must be made again if the level changes.
    LEVEL_DEPENDENT_CHOICES = ("cantrips", "prepared_spells", "known_forms",
                               "asi", "epic_boon", "epic_boon_rec",
                               "spellbook", "weapon_mastery", "maneuvers",
                               "metamagic", "invocations",
                               "invocation_choices", "extra_feats", "arcanum")

    def cc():
        """The class-specific choices made so far."""
        return data.setdefault("class_choices", {})

    def prof_bonus(level):
        return 2 + (level - 1) // 4

    def card_picker(options, current):
        """Cards you tap to choose one.
        options: list of (option_id, heading, [lines of text]).
        Returns (cards, selected) where selected["id"] is the chosen option."""
        valid = [option_id for option_id, _, _ in options]
        selected = {"id": current if current in valid else None}
        markers = {}

        def select(option_id):
            selected["id"] = option_id
            for oid, marker in markers.items():
                marker.visible = oid == option_id
            page.update()

        cards = []
        for option_id, heading, lines in options:
            marker = ft.Text("Selected", weight=ft.FontWeight.BOLD, color="green",
                             visible=selected["id"] == option_id)
            markers[option_id] = marker
            cards.append(ft.Card(content=ft.Container(
                padding=14, width=FIELD_W,
                content=ft.Column([
                    ft.Row([ft.Text(heading, size=18, weight=ft.FontWeight.BOLD),
                            marker], spacing=10),
                    *[ft.Text(line, width=FIELD_W - 30) for line in lines],
                    PrimaryButton("Choose this", width=160, height=44,
                                  on_click=lambda e, oid=option_id: select(oid)),
                ], spacing=8),
            )))
        return cards, selected

    def spell_panel_controls(name):
        """The full spell card: every stat plus the whole description."""
        info = SPELLS[name]
        kind = (f"{info['school']} cantrip" if info["level"] == 0
                else f"Level {info['level']} {info['school']}")
        width = FIELD_W - 30
        out = [ft.Text(kind, italic=True, width=width)]
        for label, key in (("Casting Time", "casting_time"), ("Range", "range"),
                           ("Components", "components"),
                           ("Duration", "duration")):
            out.append(ft.Text(f"{label}: {info[key]}", width=width,
                               weight=ft.FontWeight.W_500))
        for paragraph in info["text"]:
            out.append(ft.Text(paragraph, width=width))
        return out

    def beast_panel_controls(name):
        """A full stat block, laid out for reading."""
        b = BEASTS[name]
        width = FIELD_W - 30
        out = [ft.Text(f"{b['size']} {b['type']}", italic=True, width=width),
               ft.Text(f"AC {b['ac']}   Initiative {b['initiative']}",
                       width=width, weight=ft.FontWeight.W_500),
               ft.Text(f"HP {b['hp']}", width=width,
                       weight=ft.FontWeight.W_500),
               ft.Text(f"Speed {b['speed']}", width=width,
                       weight=ft.FontWeight.W_500)]
        abilities = "    ".join(
            f"{a} {v['score']} ({v['mod']})"
            for a, v in b["abilities"].items())
        saves = "    ".join(f"{a} {v['save']}" for a, v in b["abilities"].items())
        out.append(ft.Text(abilities, width=width))
        out.append(ft.Text("Saving throws: " + saves, width=width))
        for label, value in b["fields"].items():
            out.append(ft.Text(f"{label}: {value}", width=width))
        out.append(ft.Text(f"Challenge Rating: {b['cr']}", width=width,
                           weight=ft.FontWeight.W_500))
        for section, entries in b["sections"].items():
            out.append(ft.Text(section, weight=ft.FontWeight.BOLD, width=width))
            for entry in entries:
                out.append(ft.Text(entry, width=width))
        return out

    def spell_info(name):
        """(summary line, panel builder) for a spell, or None if unknown."""
        if name not in SPELLS:
            return None
        return spell_summary(name), (lambda: spell_panel_controls(name))

    def beast_info(name):
        if name not in BEASTS:
            return None
        return beast_summary(name), (lambda: beast_panel_controls(name))

    def with_details(top, info, summary_w=None):
        """`top` (a checkbox or label) with a Details button, a one-line
        summary and a card that opens/closes. `info` is (summary, builder)
        or None; with None you just get `top`."""
        if not info:
            return top
        summary, build = info
        panel = ft.Column([], visible=False, spacing=6)
        button = ft.TextButton("Details")

        def toggle(e):
            if not panel.controls:  # built the first time it's opened
                panel.controls = build()
            panel.visible = not panel.visible
            button.text = "Hide" if panel.visible else "Details"
            page.update()

        button.on_click = toggle
        return ft.Column([
            ft.Row([top, button], wrap=True, spacing=8),
            ft.Text(summary, size=12, width=(summary_w or FIELD_W) - 30),
            ft.Container(panel, padding=8),
        ], spacing=2)

    def always_block(names, heading):
        """Spells you get without choosing: shown with details, no checkbox."""
        if not names:
            return []
        out = [ft.Text(heading, size=18, weight=ft.FontWeight.BOLD)]
        for name in names:
            out.append(with_details(ft.Text(name, weight=ft.FontWeight.W_500),
                                    spell_info(name)))
        return out

    def multi_pick(groups, current, limit, details=None, role_of=None,
                   notes=None):
        """Checkbox lists where you can tick up to `limit` items.
        groups: list of (heading or None, [names]).
        details: a function name -> (summary, builder) (like spell_info)
        that adds a Details button to each item.
        role_of: a function name -> "Damage"/"Defence"/"Utility"; adds a
        row of filter buttons that show only that kind of item.
        notes: {name: text} shown in red under that item.
        Returns (controls, get_chosen)."""
        all_names = [name for _, names in groups for name in names]
        chosen = {name for name in (current or []) if name in all_names}
        counter = ft.Text("", weight=ft.FontWeight.BOLD)

        def refresh_counter():
            counter.value = f"Chosen {len(chosen)} of {limit}"

        controls = [counter]
        item_controls = {}     # name -> the control that shows that item
        heading_controls = []  # (heading control, [names under it])
        for heading, names in groups:
            if heading:
                head = ft.Text(heading, size=18, weight=ft.FontWeight.BOLD)
                heading_controls.append((head, names))
                controls.append(head)
            for name in names:
                box = ft.Checkbox(label=name, value=name in chosen)

                def changed(e, box=box, name=name):
                    if box.value:
                        if len(chosen) >= limit:
                            box.value = False  # already at the limit
                        else:
                            chosen.add(name)
                    else:
                        chosen.discard(name)
                    refresh_counter()
                    page.update()

                box.on_change = changed
                item = with_details(box, details(name)) if details else box
                if notes and name in notes:
                    item = ft.Column([
                        item,
                        ft.Text(notes[name], color="red", width=FIELD_W - 30,
                                weight=ft.FontWeight.W_500)], spacing=2)
                item_controls[name] = item
                controls.append(item)

        if role_of:
            showing = ft.Text("Showing: All spells", italic=True)

            def show_role(role):
                shown = 0
                for name, item in item_controls.items():
                    item.visible = role is None or role_of(name) == role
                    shown += item.visible
                for head, names in heading_controls:
                    head.visible = any(item_controls[n].visible for n in names)
                showing.value = (f"Showing: {role} spells ({shown})"
                                 if role else "Showing: All spells")
                page.update()

            buttons = [PrimaryButton("All", width=90, height=40,
                                     on_click=lambda e: show_role(None))]
            for role in SPELL_ROLE_NAMES:
                buttons.append(PrimaryButton(
                    role, width=110, height=40,
                    on_click=lambda e, r=role: show_role(r)))
            controls[1:1] = [
                ft.Text("Sort by what a spell does: Damage hurts enemies, "
                        "Defence heals and protects, Utility is everything "
                        "else.", italic=True, width=FIELD_W),
                ft.Row(buttons, wrap=True, spacing=8), showing]
        refresh_counter()
        return controls, lambda: [n for n in all_names if n in chosen]

    def relevant_choices():
        """Class choices that actually apply at the character's level."""
        if is_generic():
            return g_relevant_choices()
        return {}

    def apply_asi(scores, entry, limit=20):
        bump = 2 if entry["type"] == "plus2" else 1
        for abbr in entry["abilities"]:
            current = scores.get(abbr, 10)
            scores[abbr] = max(current, min(current + bump, limit))

    def base_scores():
        """The scores you typed plus your background's bonus."""
        scores = dict(data.get("ability_scores", {}))
        for abbr, amount in (data.get("background_bonus") or {}).items():
            if abbr in scores:
                scores[abbr] = min(scores[abbr] + amount, 20)
        return scores

    def bg_info():
        return BACKGROUND_DATA.get(data.get("background"))

    def background_skill_dups():
        """Background skills you also picked as a class (or other) skill."""
        info = bg_info()
        held = set(cc().get("skills", [])) | set(cc().get("other_skills", []))
        return [s for s in (info["skills"] if info else []) if s in held]

    def background_skills():
        """The skills your background really gives you. A skill you already
        have from your class is swapped for the replacement you chose."""
        info = bg_info()
        if not info:
            return []
        dups = background_skill_dups()
        swaps = data.get("background_skill_swaps", {})
        out = []
        for skill in info["skills"]:
            if skill not in dups:
                out.append(skill)
            elif swaps.get(skill):
                out.append(swaps[skill])
        return out

    def scores_before(level_key):
        """Ability scores as they stand before the ASI at this level."""
        scores = base_scores()
        for lv, entry in sorted(cc().get("asi", {}).items(),
                                key=lambda item: int(item[0])):
            if int(lv) < level_key:
                apply_asi(scores, entry)
        return scores

    def final_scores(include_boon=True):
        scores = base_scores()
        picked = relevant_choices()
        asi = picked.get("asi", {})
        for lv in sorted(asi, key=int):
            apply_asi(scores, asi[lv])
        boon = picked.get("epic_boon_rec")
        if include_boon and boon:  # Epic Boons can raise a score up to 30
            apply_asi(scores, {"type": "feat",
                               "abilities": boon.get("abilities", [])}, 30)
        return scores

    def describe_asi(entry):
        if entry["type"] == "plus2":
            return f"+2 {entry['abilities'][0]}"
        if entry["type"] == "plus1x2":
            return f"+1 {entry['abilities'][0]} and +1 {entry['abilities'][1]}"
        return f"{entry['feat']} (+1 {entry['abilities'][0]})"

    # ---- Ability Score Improvement (levels 4, 8, 12, 16) ----
    ABILITY_LABELS = {abbr: f"{full} ({abbr})" for full, abbr in ABILITIES}
    LABEL_TO_ABBR = {label: abbr for abbr, label in ABILITY_LABELS.items()}
    ASI_MODES = ["Increase one ability score by 2",
                 "Increase two ability scores by 1 each",
                 "Take a feat"]
    ASI_MODE_BY_TYPE = {"plus2": ASI_MODES[0], "plus1x2": ASI_MODES[1],
                        "feat": ASI_MODES[2]}

    def asi_step(level_key):
        key = str(level_key)
        slot = f"asi{level_key}"
        saved = cc().get("asi", {}).get(key, {})
        saved_abilities = saved.get("abilities", [])
        scores = scores_before(level_key)

        taken = taken_feats(exclude=slot)
        caps = character_capabilities(exclude=slot)
        eligible = [name for name, feat in FEATS.items()
                    if name != "Ability Score Improvement"
                    and feat["category"] in ("Origin", "General")
                    and feat_eligible(name, level_key, scores, taken, caps)]

        labels = [ABILITY_LABELS[abbr] for _, abbr in ABILITIES]

        def saved_label(index, kind):
            if saved.get("type") == kind and len(saved_abilities) > index:
                return ABILITY_LABELS.get(saved_abilities[index])
            return None

        mode_dd = make_dropdown("What do you want to do? *", ASI_MODES,
                                ASI_MODE_BY_TYPE.get(saved.get("type")))
        one_dd = make_dropdown("Ability to increase by 2 *", labels,
                               saved_label(0, "plus2"))
        two_a = make_dropdown("First ability (+1) *", labels,
                              saved_label(0, "plus1x2"))
        two_b = make_dropdown("Second ability (+1) *", labels,
                              saved_label(1, "plus1x2"))
        two_box = ft.Column([two_a, two_b])
        feat_dd = make_dropdown(
            "Feat *", eligible,
            saved.get("feat") if saved.get("feat") in eligible else None)
        feat_note = ft.Text("", italic=True, width=FIELD_W)
        feat_detail = ft.Column([], spacing=4)
        feat_ability_dd = make_dropdown("Ability the feat raises by 1 *", [], None)
        feat_box = ft.Column([feat_dd, feat_note, feat_detail, feat_ability_dd])

        def prereq_text(name):
            pre = FEATS[name].get("prerequisite")
            return pre["text"] if pre else "nothing extra"

        def fill_feat_abilities():
            name = feat_dd.value
            if name in eligible:
                allowed = feat_ability_options(name, scores)
                feat_ability_dd.options = [Option(ABILITY_LABELS[a])
                                           for a in allowed]
                feat_ability_dd.visible = len(allowed) > 0
                raises = (f"Raises {' or '.join(allowed)} by 1. "
                          if allowed else "")
                feat_note.value = f"{raises}Needs: {prereq_text(name)}."
                feat_detail.controls = feat_block(name)
            else:
                feat_ability_dd.options = []
                feat_ability_dd.visible = False
                feat_note.value = ""
                feat_detail.controls = []

        def set_visibility():
            one_dd.visible = mode_dd.value == ASI_MODES[0]
            two_box.visible = mode_dd.value == ASI_MODES[1]
            feat_box.visible = mode_dd.value == ASI_MODES[2]

        def mode_changed(e):
            set_visibility()
            page.update()

        def feat_changed(e):
            feat_ability_dd.value = None
            fill_feat_abilities()
            page.update()

        fill_feat_abilities()
        if saved.get("type") == "feat" and saved_abilities:
            feat_ability_dd.value = ABILITY_LABELS.get(saved_abilities[0])
        set_visibility()
        on_pick(mode_dd, mode_changed)
        on_pick(feat_dd, feat_changed)

        def collect():
            mode = mode_dd.value
            if not mode:
                return "Please choose what to do at this level."
            new_scores = dict(scores)
            if mode == ASI_MODES[0]:
                abbr = LABEL_TO_ABBR.get(one_dd.value)
                if not abbr:
                    return "Choose the ability to increase."
                new_scores[abbr] += 2
                entry = {"type": "plus2", "abilities": [abbr]}
            elif mode == ASI_MODES[1]:
                first = LABEL_TO_ABBR.get(two_a.value)
                second = LABEL_TO_ABBR.get(two_b.value)
                if not first or not second:
                    return "Choose two abilities."
                if first == second:
                    return "Pick two different abilities."
                new_scores[first] += 1
                new_scores[second] += 1
                entry = {"type": "plus1x2", "abilities": [first, second]}
            else:
                if not feat_dd.value:
                    return "Please choose a feat."
                allowed = feat_ability_options(feat_dd.value, scores)
                abbrs = []
                if allowed:
                    abbr = LABEL_TO_ABBR.get(feat_ability_dd.value)
                    if not abbr or abbr not in allowed:
                        return "Choose which ability the feat raises by 1."
                    new_scores[abbr] += 1
                    abbrs = [abbr]
                entry = {"type": "feat", "feat": feat_dd.value,
                         "abilities": abbrs}
                if saved.get("feat") == feat_dd.value:
                    entry["choices"] = saved.get("choices", {})
                else:
                    entry["choices"] = {}
            too_high = [a for a, value in new_scores.items()
                        if value > 20 and value > scores.get(a, 0)]
            if too_high:
                return (f"That would take {', '.join(too_high)} above 20, "
                        "which is the maximum.")
            cc().setdefault("asi", {})[key] = entry
            return None

        score_line = "Your scores now: " + ", ".join(
            f"{abbr} {scores.get(abbr, 10)}" for _, abbr in ABILITIES)
        return (f"Level {level_key}: Ability Score Improvement",
                score_line + ". Take the improvement, or a feat you qualify "
                "for: Origin and General feats are listed, and feats you "
                "can't take yet (or already have) are left out. A feat that "
                "needs more choices asks for them on the next screens.",
                [mode_dd, one_dd, two_box, feat_box], collect)

    def boon_step():
        scores = final_scores(include_boon=False)
        taken = taken_feats(exclude="boon")
        caps = character_capabilities(exclude="boon")
        names = [n for n, f in FEATS.items()
                 if f["category"] == "Epic Boon"
                 and feat_eligible(n, data["level"], scores, taken, caps)]
        saved = cc().get("epic_boon_rec") or {}
        dd = make_dropdown("Epic Boon *", names, cc().get("epic_boon"))
        detail = ft.Column(feat_block(dd.value), spacing=4)
        ability_dd = make_dropdown("Ability the boon raises by 1 *", [], None)
        note = ft.Text("", italic=True, width=FIELD_W)

        def fill():
            allowed = []
            if dd.value in names:
                inc = FEATS[dd.value].get("ability_increase")
                allowed = [a for a in (inc["options"] if inc else [])
                           if scores.get(a, 10) < inc["maximum"]]
            ability_dd.options = [Option(ABILITY_LABELS[a]) for a in allowed]
            ability_dd.visible = bool(allowed)
            note.value = (f"Raises {' or '.join(allowed)} by 1, up to 30."
                          if allowed else "")
            detail.controls = feat_block(dd.value) if dd.value in names else []

        def changed(e):
            ability_dd.value = None
            fill()
            page.update()

        fill()
        if saved.get("feat") == dd.value and saved.get("abilities"):
            ability_dd.value = ABILITY_LABELS.get(saved["abilities"][0])
        on_pick(dd, changed)

        def collect():
            if not dd.value:
                return "Please choose an Epic Boon."
            abbrs = []
            if ability_dd.visible and ability_dd.options:
                abbr = LABEL_TO_ABBR.get(ability_dd.value)
                if not abbr:
                    return "Choose which ability the boon raises by 1."
                abbrs = [abbr]
            cc()["epic_boon"] = dd.value
            keep = saved.get("choices", {}) if saved.get("feat") == dd.value else {}
            cc()["epic_boon_rec"] = {"feat": dd.value, "abilities": abbrs,
                                     "choices": keep}
            return None

        return ("Level 19: Epic Boon",
                "Choose an Epic Boon feat. It can raise an ability score by 1, "
                "up to a maximum of 30.",
                [dd, note, detail, ability_dd], collect)

    # ======================================================================
    # CLASS STEPS (all twelve classes)
    # Driven by classes.json (tables, features, spell lists, subclasses) and
    # the decision list in class_rules.py.
    # ======================================================================

    def is_generic():
        return data.get("class") in GENERIC_CLASSES and bool(data.get("level"))

    def g_cls():
        return data["class"]

    def g_sub():
        if data.get("level", 1) >= SUBCLASS_LEVEL:
            return cc().get("subclass")
        return None

    def g_specs():
        return decisions_for(g_cls(), g_sub(), data["level"])

    def g_order():
        """The Cleric's Divine Order or the Druid's Primal Order."""
        return cc().get("divine_order") or cc().get("primal_order")

    def g_profile():
        return spell_profile(g_cls(), g_sub(), data["level"], g_order())

    def g_always():
        """Spells always prepared (class and subclass), not counted."""
        names = (class_always_prepared(g_cls(), data["level"])
                 + sub_always_prepared(g_cls(), g_sub(), data["level"],
                                       cc().get("land_type")))
        return list(dict.fromkeys(names))

    ALL_CANTRIPS = {name for info in CLASS_DATA.values()
                    for name in info["spell_list"].get("0", [])}

    def g_free_cantrips():
        """Always-known cantrips that come from a subclass or feature."""
        return [n for n in g_always() if n in ALL_CANTRIPS]

    def g_lesson_slots():
        if not any(s["type"] == "invocations" for s in g_specs()):
            return []
        return [f"lesson{i}" for i, n in enumerate(cc().get("invocations", []))
                if n == "Lessons of the First Ones"]

    # ---- skills ----
    def g_class_skill_options():
        options = CLASS_DATA[g_cls()]["skills"]["options"]
        return list(ALL_SKILLS if options == "any" else options)

    def g_skill_picks(exclude=None):
        """Every skill proficiency chosen so far (class, extras, subclass)."""
        out = (background_skills() + list(cc().get("skills", []))
               + list(cc().get("other_skills", [])))
        for spec in g_specs():
            value = cc().get(spec["key"])
            if spec["key"] == exclude or not value:
                continue
            if spec["type"] == "skills":
                out += value
            elif spec["type"] == "skill_tool":
                out.append(value["skill"])
        return list(dict.fromkeys(out))

    def g_expertise_held(exclude=None):
        out = []
        for spec in g_specs():
            if spec["type"] == "expertise" and spec["key"] != exclude:
                out += cc().get(spec["key"], [])
        return out

    def g_skills_step():
        info = CLASS_DATA[g_cls()]["skills"]
        bg = bg_info()
        from_bg = list(bg["skills"]) if bg else []
        options = g_class_skill_options()
        count = info["choose"]
        controls, chosen = multi_pick(
            [(None, options)],
            [s for s in cc().get("skills", []) if s in options], count)
        extra_controls, extra_chosen = multi_pick(
            [("Skills from your species or other sources (optional)",
              list(ALL_SKILLS))],
            cc().get("other_skills"), len(ALL_SKILLS))

        bg_controls = []
        if from_bg:
            bg_controls = [ft.Text(
                f"From your {data.get('background')} background",
                size=18, weight=ft.FontWeight.BOLD)]
            bg_controls += [ft.Text(f"\u2713 {name}",
                                    weight=ft.FontWeight.W_500)
                            for name in from_bg]
            bg_controls.append(ft.Divider())

        def collect():
            picked = chosen()
            extra = extra_chosen()
            cc()["skills"] = picked
            cc()["other_skills"] = extra
            if len(picked) != count:
                return (f"Choose exactly {count} skills "
                        f"(you have {len(picked)}).")
            both = [s for s in picked if s in extra]
            if both:
                return (f"{both[0]} is ticked in both lists. Take it in "
                        "just one of them.")
            return None

        return (f"{g_cls()} Skills",
                f"Choose {count} skills your {g_cls()} is trained in. "
                + (f"Your background already gives you "
                   f"{' and '.join(from_bg)}. If you pick one of those here "
                   "too, the next screen lets you swap the duplicate for "
                   "any other skill. "
                   if from_bg else "")
                + "If your species gives you a skill (for example Elf's "
                "Keen Senses), tick it in the second list so Expertise can "
                "see it. That list is optional.",
                bg_controls + controls + [ft.Divider()] + extra_controls,
                collect)

    def g_bg_swap_step():
        """Background skills you also picked as class skills: choose a
        replacement for each duplicate (any skill you don't have yet)."""
        info = bg_info()
        dups = background_skill_dups()
        swaps = data.get("background_skill_swaps", {})
        fixed = [s for s in info["skills"] if s not in dups]
        held = (set(cc().get("skills", [])) | set(cc().get("other_skills", []))
                | set(fixed))
        options = [s for s in ALL_SKILLS if s not in held]
        dropdowns = {}
        controls = []
        for skill in dups:
            dd = make_dropdown(f"Replace {skill} *", options,
                               swaps.get(skill) if swaps.get(skill) in options
                               else None)
            dropdowns[skill] = dd
            controls.append(dd)

        def collect():
            picked = {}
            for skill, dd in dropdowns.items():
                if not dd.value:
                    return f"Choose a replacement for {skill}."
                picked[skill] = dd.value
            if len(set(picked.values())) != len(picked):
                return "Pick a different replacement for each skill."
            data["background_skill_swaps"] = picked
            return None

        return ("Background Skill Replacement",
                f"Your {data.get('background')} background gives you "
                f"{' and '.join(info['skills'])}, but you already have "
                f"{' and '.join(dups)} from your class. A skill you already "
                "have can't be gained twice, so choose any other skill "
                "instead.",
                controls, collect)

    def g_extra_skills_step(spec):
        key, count = spec["key"], spec["count"]
        have = g_skill_picks(exclude=key)
        if spec["pool"] == "class":
            base = g_class_skill_options()
        elif spec["pool"] == "any":
            base = list(ALL_SKILLS)
        else:
            base = list(spec["pool"])
        options = [s for s in base if s not in have]
        controls, chosen = multi_pick([(None, options)], cc().get(key), count)

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return (f"Choose exactly {count} "
                        f"(you have {len(picked)}).")
            return None

        return (spec["title"], spec.get("subtitle", "Choose your skills."),
                controls, collect)

    def g_expertise_step(spec):
        key, count = spec["key"], spec["count"]
        held = g_expertise_held(exclude=key)
        pool = [s for s in g_skill_picks() if s not in held]
        if spec.get("restrict"):
            pool = [s for s in pool if s in spec["restrict"]]
        pool = sorted(pool)
        saved = [s for s in cc().get(key, []) if s in pool]
        controls, chosen = multi_pick([(None, pool)], saved, count)
        note = ""
        if len(pool) < count:
            note = (" You don't have enough skills to choose from yet: go "
                    "back to the skills screen and tick the skills your "
                    "background or species gives you.")

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return (f"Choose exactly {count} "
                        f"(you have {len(picked)}).")
            return None

        return (spec["title"],
                f"Pick {count} of your skills. Expertise doubles your "
                "Proficiency Bonus for that skill. You can only pick skills "
                "you are already trained in." + note,
                controls, collect)

    def g_skill_tool_step(spec):
        key = spec["key"]
        saved = cc().get(key) or {}
        have = g_skill_picks(exclude=key)
        options = [s for s in g_class_skill_options() if s not in have]
        skill_dd = make_dropdown("Skill *", options,
                                 saved.get("skill") if saved.get("skill")
                                 in options else None)
        tool_dd = make_dropdown("Artisan's Tools *", ARTISAN_TOOLS,
                                saved.get("tool"))

        def collect():
            if not skill_dd.value or not tool_dd.value:
                return "Choose a skill and a set of Artisan's Tools."
            cc()[key] = {"skill": skill_dd.value, "tool": tool_dd.value}
            return None

        return (spec["title"],
                "You gain proficiency in one skill from your class list and "
                "one type of Artisan's Tools.",
                [skill_dd, tool_dd], collect)

    def g_tools_step(spec):
        key, count = spec["key"], spec["count"]
        if spec["pool"] == "instruments":
            groups = [(None, list(MUSICAL_INSTRUMENTS))]
        else:
            groups = [("Artisan's Tools", list(ARTISAN_TOOLS)),
                      ("Musical Instruments", list(MUSICAL_INSTRUMENTS))]
        controls, chosen = multi_pick(groups, cc().get(key), count)

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return f"Choose exactly {count} (you have {len(picked)})."
            return None

        return (spec["title"],
                f"Your {g_cls()} is trained with {count} tool"
                f"{'s' if count != 1 else ''}. Choose exactly {count}.",
                controls, collect)

    def g_languages_step(spec):
        key, count = spec["key"], spec["count"]
        saved = cc().get(key, [])
        dds = [make_dropdown(f"Language {i + 1} *", LANGUAGES,
                             saved[i] if i < len(saved) else None)
               for i in range(count)]

        def collect():
            values = [dd.value for dd in dds]
            cc()[key] = [v for v in values if v]
            if not all(values):
                return "Please choose every language."
            if len(set(values)) != len(values):
                return "Pick different languages."
            return None

        return (spec["title"],
                "Everyone already knows Common. Check the languages your "
                "species and background give you so you don't pick the same "
                "one twice.",
                dds, collect)

    # ---- weapons ----
    def weapon_info(name):
        category, kind, damage, props, mastery = WEAPONS[name]

        def build():
            width = FIELD_W - 30
            return [
                ft.Text(f"{category} {kind} weapon", italic=True, width=width),
                ft.Text(f"Damage: {damage}", width=width,
                        weight=ft.FontWeight.W_500),
                ft.Text("Properties: " + (props or "none"), width=width),
                ft.Text(f"Mastery: {mastery}", width=width,
                        weight=ft.FontWeight.BOLD),
                ft.Text(MASTERY_TEXT[mastery], width=width),
            ]

        return f"{category} {kind.lower()} | {damage} | Mastery: {mastery}", build

    def g_weapons_step(spec):
        key = spec["key"]
        count = count_of(spec, data["level"], g_cls())
        pool = weapon_pool(g_cls())
        groups = []
        for category in ("Simple", "Martial"):
            for kind in ("Melee", "Ranged"):
                names = [n for n in pool
                         if WEAPONS[n][0] == category and WEAPONS[n][1] == kind]
                if names:
                    groups.append((f"{category} {kind.lower()} weapons", names))
        controls, chosen = multi_pick(groups, cc().get(key), count,
                                      details=weapon_info)

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return (f"Choose exactly {count} kinds of weapon "
                        f"(you have {len(picked)}).")
            return None

        return ("Weapon Mastery",
                f"Choose {count} kinds of weapon. You can use each one's "
                "mastery property, a special trick (tap Details to read it). "
                "You can change your choices after a Long Rest.",
                controls, collect)

    # ---- cards (choose one) ----
    def g_cards_step(spec):
        key = spec["key"]
        if spec.get("tables"):
            # one card per spell table of the subclass (Circle of the Land)
            tables = sub_info(g_cls(), spec["sub"])["always_prepared"]
            options = []
            for title, table in tables.items():
                land = title.split()[0]
                lines = ["Spells that are always prepared:"]
                for gained_at, names in sorted(table.items(),
                                               key=lambda kv: int(kv[0])):
                    if int(gained_at) <= data["level"]:
                        lines.append(f"Level {gained_at}: {', '.join(names)}")
                if data["level"] >= 10 and land in LAND_RESISTANCE:
                    lines.append(f"You resist {LAND_RESISTANCE[land]} damage.")
                options.append((land, land, lines))
        elif spec.get("options"):
            options = [(oid, oid, lines) for oid, lines in spec["options"]]
        else:
            options = feature_cards(g_cls(), spec["from_feature"],
                                    spec.get("sub"))
        cards, selected = card_picker(options, cc().get(key))

        def collect():
            if selected["id"] is None:
                return "Please tap one of the options."
            if cc().get(key) != selected["id"]:
                for other in spec.get("resets", []):
                    cc().pop(other, None)
            cc()[key] = selected["id"]
            return None

        return (spec["title"], spec.get("subtitle",
                                        "Required: tap the one you want."),
                cards, collect)

    # ---- long option lists (maneuvers, metamagic) ----
    def g_options_step(spec):
        key = spec["key"]
        listing = CLASS_DATA[g_cls()]["options"][spec["option_list"]]
        by_name = {o["name"]: o for o in listing}
        count = count_of(spec, data["level"], g_cls())

        def info(name):
            option = by_name[name]

            def build():
                width = FIELD_W - 30
                out = []
                if option.get("cost"):
                    out.append(ft.Text("Cost: " + option["cost"], width=width,
                                       weight=ft.FontWeight.W_500))
                if option.get("prerequisite"):
                    out.append(ft.Text("Needs: " + option["prerequisite"],
                                       width=width, italic=True))
                for para in option["text"].split("\n\n"):
                    out.append(ft.Text(para, width=width))
                return out

            return option_summary(option), build

        controls, chosen = multi_pick([(None, list(by_name))], cc().get(key),
                                      count, details=info)

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return f"Choose exactly {count} (you have {len(picked)})."
            return None

        return (spec["title"],
                f"Choose {count}. Tap Details to read what each one does.",
                controls, collect)

    # ---- Fighting Style (a feat, or an alternative option) ----
    def g_fighting_style_step(spec):
        key = spec["key"]
        saved = slot_record(key) or {}
        alternative = spec.get("alternative")
        names = []
        if FEATS:
            taken = taken_feats(exclude=key)
            caps = character_capabilities(exclude=key)
            scores = dict(data.get("ability_scores", {}))
            names = [n for n, f in FEATS.items()
                     if f["category"] == "Fighting Style"
                     and feat_eligible(n, data["level"], scores, taken, caps)]
        options = list(names)
        alt_label = None
        if alternative:
            alt_label = (f"{alternative[0]} (learn two {alternative[1]} "
                         "cantrips instead of a feat)")
            options.append(alt_label)
        current = saved.get("feat") or (alt_label if saved.get("alt") else None)
        dd = make_dropdown("Fighting Style *", options,
                           current if current in options else None)
        detail = ft.Column(feat_block(dd.value) if dd.value in names else [],
                           spacing=4)
        text_box = None
        if not FEATS:
            text_box = ft.TextField(label="Fighting Style feat *",
                                    width=FIELD_W, value=saved.get("feat", ""))

        def changed(e):
            detail.controls = feat_block(dd.value) if dd.value in names else []
            page.update()

        on_pick(dd, changed)

        def collect():
            label = f"Fighting Style feat ({g_cls()})"
            if text_box is not None:
                text = (text_box.value or "").strip()
                if not text:
                    return "Please enter a Fighting Style feat."
                cc().setdefault("fighting_styles", {})[key] = {
                    "feat": text, "choices": {}, "fixed": [],
                    "abilities": [], "label": label}
                return None
            if not dd.value:
                return "Please choose a Fighting Style."
            if dd.value == alt_label:
                keep = saved.get("cantrips", []) if saved.get("alt") else []
                rec = {"alt": alternative[0], "cantrips": keep,
                       "label": f"Fighting Style option ({g_cls()})"}
            else:
                keep = saved.get("choices", {}) if saved.get(
                    "feat") == dd.value else {}
                rec = {"feat": dd.value, "choices": keep, "fixed": [],
                       "abilities": [], "label": label}
            cc().setdefault("fighting_styles", {})[key] = rec
            return None

        controls = [text_box] if text_box is not None else [dd, detail]
        extra = (f" Or take {alternative[0]}." if alternative else "")
        return (spec["title"],
                "Choose a Fighting Style feat. Feats you don't qualify for, "
                "or already have, are left out." + extra,
                controls, collect)

    def g_alt_cantrips_step(spec):
        key = spec["key"]
        rec = slot_record(key)
        alt_name, list_class = spec["alternative"]
        pool = spell_list(list_class, 0)
        controls, chosen = multi_pick([(None, pool)], rec.get("cantrips"), 2,
                                      details=spell_info, role_of=spell_role,
                                      notes=g_notes(skip={("alt", key)}))

        def collect():
            picked = chosen()
            rec["cantrips"] = picked
            if len(picked) != 2:
                return f"Choose exactly 2 cantrips (you have {len(picked)})."
            return None

        return (f"{alt_name}: Two {list_class} Cantrips",
                f"Choose two {list_class} cantrips. They count as "
                f"{g_cls()} spells for you.",
                controls, collect)

    # ---- Wild Shape forms (Druid) ----
    def g_beasts_step(spec):
        key = spec["key"]
        count, max_cr, can_fly = wild_shape_forms(data["level"])
        fly = ("can have a flying speed" if can_fly
               else "can't have a flying speed")
        if not BEASTS:  # beasts.json missing: type the names in instead
            saved = cc().get(key, [])
            box = ft.TextField(
                label=f"Your {count} Wild Shape forms (one per line) *",
                width=FIELD_W, multiline=True, min_lines=count,
                max_lines=count + 4, value="\n".join(saved))

            def suggest(e):
                box.value = "\n".join(SUGGESTED_FORMS)
                page.update()

            def collect_text():
                names = []
                for line in (box.value or "").splitlines():
                    name = line.strip()
                    if name and name.lower() not in [n.lower() for n in names]:
                        names.append(name)
                cc()[key] = names
                if len(names) != count:
                    return (f"List exactly {count} different forms "
                            f"(you have {len(names)}).")
                return None

            return (spec["title"],
                    f"You know {count} beast forms. Each must be a Beast of "
                    f"challenge rating {max_cr} or lower that {fly}. Pick "
                    "them from your handbook's list of Beasts. Good starters "
                    "are " + ", ".join(SUGGESTED_FORMS) + ".",
                    [box, PrimaryButton("Fill in the starter forms", width=240,
                                        height=44, on_click=suggest)],
                    collect_text)
        moon = g_sub() == "Circle of the Moon"
        names = eligible_beasts(max_cr, can_fly,
                                data["level"] if moon else 0)
        by_cr = {}
        for name in names:
            by_cr.setdefault(beast_cr(name), []).append(name)
        groups = [(f"Challenge Rating {cr}", sorted(by_cr[cr]))
                  for cr in sorted(by_cr)]
        current = [n for n in cc().get(key, []) if n in names]
        if not current:
            current = [n for n in SUGGESTED_FORMS if n in names]
        controls, chosen = multi_pick(groups, current, count,
                                      details=beast_info)

        def collect():
            picked = chosen()
            cc()[key] = picked
            if len(picked) != count:
                return (f"Choose exactly {count} forms "
                        f"(you have {len(picked)}).")
            return None

        extra = ""
        if moon:
            extra = (" As a Circle of the Moon Druid you can also use Beasts "
                     f"up to CR {data['level'] // 3} (your level divided by 3).")
        return (spec["title"],
                f"Choose {count} Beast forms. Each is a Beast of challenge "
                f"rating {max_cr} or lower that {fly}." + extra +
                " The recommended starters are ticked for you. Tap Details "
                "to read a creature's full stat block.",
                controls, collect)

    # ---- subclass ----
    def g_forget_sub_choices(new_sub):
        for spec in DECISIONS_ALL.get(g_cls(), []):
            if spec.get("sub") and spec["sub"] != new_sub:
                cc().pop(spec["key"], None)
                cc().get("fighting_styles", {}).pop(spec["key"], None)
        for key in ("cantrips", "prepared_spells", "spellbook", "known_forms"):
            cc().pop(key, None)

    def g_subclass_step():
        level = data["level"]
        options = []
        for name in subclass_names(g_cls()):
            info = sub_info(g_cls(), name)
            lines = [info["tagline"]] if info.get("tagline") else []
            for feature in info["features"]:
                if feature["level"] <= level:
                    lines.append(f"Level {feature['level']} - "
                                 f"{feature['name']}: "
                                 f"{first_sentence(feature['text'], 150)}")
            options.append((name, name, lines))
        cards, selected = card_picker(options, cc().get("subclass"))

        def collect():
            if selected["id"] is None:
                return "Please tap one of the options."
            if cc().get("subclass") != selected["id"]:
                g_forget_sub_choices(selected["id"])
            cc()["subclass"] = selected["id"]
            return None

        return (f"Choose Your {g_cls()} Subclass",
                f"A {g_cls()} picks a subclass at level {SUBCLASS_LEVEL}. "
                "Required: tap the one you want.",
                cards, collect)

    # ---- spells ----
    def spell_note_text(source):
        return (f"You already have this spell from {source}, so you don't "
                "need to choose it.")

    def g_spell_sources(skip=None):
        """{spell: where you already get it} from this class's own features.
        `skip` is a set of (kind, key) to leave out (the screen asking)."""
        skip = skip or set()
        label = g_cls()
        out = {}

        def add(kind, key, names, text):
            if (kind, key) in skip:
                return
            for name in names:
                out.setdefault(name, text)

        add("cantrips", "", cc().get("cantrips", []), f"your {label} cantrips")
        add("prepared", "", cc().get("prepared_spells", []),
            f"your {label} prepared spells")
        add("spellbook", "", cc().get("spellbook", []),
            f"your {label} spellbook")
        add("always", "", g_always(), f"your {label} features")
        prof = g_profile()
        if prof:
            add("fixed", "", prof["fixed_cantrips"], f"your {prof['label']} "
                "features")
        for key, rec in cc().get("fighting_styles", {}).items():
            if rec.get("alt"):
                add("alt", key, rec.get("cantrips", []),
                    f"your {rec['alt']} option")
        for lv, name in cc().get("arcanum", {}).items():
            add("arcanum", lv, [name], "your Mystic Arcanum")
        invocations = cc().get("invocations", [])
        for index, name in enumerate(invocations):
            option = next((o for o in CLASS_DATA["Warlock"]["options"]
                           ["invocations"] if o["name"] == name), None)
            if option:
                for spell in re.findall(
                        r"(?:can (?:also )?cast|learn the) ([A-Z][A-Za-z’' ]+?)"
                        r"(?: spell| on yourself| without| once| as)",
                        option["text"]):
                    add("inv", str(index), [spell.replace("’", "'")],
                        f"your {name} invocation")
            choice = cc().get("invocation_choices", {}).get(str(index))
            if name == "Pact of the Tome" and isinstance(choice, dict):
                add("tome", str(index),
                    choice.get("cantrips", []) + choice.get("rituals", []),
                    "your Book of Shadows")
        return out

    def g_notes(skip=None):
        notes = dict(known_spell_notes())
        for name, source in g_spell_sources(skip).items():
            notes.setdefault(name, spell_note_text(source))
        return notes

    def g_default_ticks(kind, pool, saved, limit):
        if saved:
            return saved
        return recommended_spells(g_cls(), g_sub(), kind, pool)[:limit]

    def g_cantrips_step():
        prof = g_profile()
        limit = prof["cantrips"]
        fixed = prof["fixed_cantrips"]
        free = g_free_cantrips()
        pool = [s for s in spell_list(prof["list_class"], 0)
                if s not in fixed and s not in free]
        saved = [n for n in cc().get("cantrips", []) if n in pool] or None
        controls, chosen = multi_pick(
            [(None, pool)], g_default_ticks("cantrips", pool, saved, limit),
            limit, details=spell_info, role_of=spell_role,
            notes=g_notes(skip={("cantrips", "")}))
        controls = always_block(fixed + free, "You always know") + controls

        def collect():
            picked = chosen()
            cc()["cantrips"] = picked
            if len(picked) != limit:
                return (f"Choose exactly {limit} cantrips "
                        f"(you have {len(picked)}).")
            return None

        extra = ""
        if g_cls() == "Cleric" and cc().get("divine_order") == "Thaumaturge":
            extra = " This includes the extra cantrip from being a Thaumaturge."
        if g_cls() == "Druid" and cc().get("primal_order") == "Magician":
            extra = " This includes the extra cantrip from being a Magician."
        if fixed or free:
            extra += f" You also always know {', '.join(fixed + free)}."
        return ("Choose Your Cantrips",
                f"Choose exactly {limit} cantrips from the "
                f"{prof['list_class']} spell list. They cost no spell slots."
                + extra + " The handbook's recommended picks are ticked "
                "for you; change them if you like.",
                controls, collect)

    def g_spells_by_level(prof, source_class=None):
        """[(heading, [names])] of level 1+ spells you could pick."""
        always = g_always()
        groups = []
        for spell_level in range(1, prof["max_level"] + 1):
            if prof["kind"] == "wizard" and source_class is None:
                names = [n for n in cc().get("spellbook", [])
                         if n in spell_list("Wizard", spell_level)]
            else:
                lists = [source_class or prof["list_class"]]
                if (g_cls() == "Bard" and data["level"] >= 10
                        and source_class is None):
                    lists += ["Cleric", "Druid", "Wizard"]  # Magical Secrets
                names = sorted({n for lc in lists
                                for n in spell_list(lc, spell_level)})
            names = [n for n in names if n not in always]
            if names:
                groups.append((spell_heading(spell_level), names))
        return groups

    def g_spellbook_step():
        prof = g_profile()
        limit = prof["spellbook"]
        groups = g_spells_by_level(prof, source_class="Wizard")
        pool = [n for _, names in groups for n in names]
        saved = cc().get("spellbook")
        controls, chosen = multi_pick(
            groups, g_default_ticks("spellbook", pool, saved, limit), limit,
            details=spell_info, role_of=spell_role,
            notes=g_notes(skip={("spellbook", "")}))

        def collect():
            picked = chosen()
            cc()["spellbook"] = picked
            cc().pop("prepared_spells", None)
            if len(picked) != limit:
                return (f"Choose exactly {limit} spells "
                        f"(you have {len(picked)}).")
            return None

        return ("Your Spellbook",
                f"Your spellbook holds {limit} Wizard spells: six at level 1 "
                "and two more for every level after that. Each must be a "
                f"level you have spell slots for (up to level "
                f"{prof['max_level']}). Next you'll prepare spells from it.",
                controls, collect)

    def g_prepared_step():
        prof = g_profile()
        limit = prof["prepared"]
        groups = g_spells_by_level(prof)
        pool = [n for _, names in groups for n in names]
        saved = [n for n in cc().get("prepared_spells", []) if n in pool]
        controls, chosen = multi_pick(
            groups, g_default_ticks("prepared", pool, saved, limit), limit,
            details=spell_info, role_of=spell_role,
            notes=g_notes(skip={("prepared", "")}))
        always = [n for n in g_always() if n not in ALL_CANTRIPS]
        controls = always_block(always, "Always prepared (not counted)") + controls

        def collect():
            picked = chosen()
            cc()["prepared_spells"] = picked
            if len(picked) != limit:
                return (f"Choose exactly {limit} spells "
                        f"(you have {len(picked)}).")
            return None

        where = ("your spellbook" if prof["kind"] == "wizard"
                 else f"the {prof['list_class']} spell list")
        extra = ""
        if g_cls() == "Bard" and data["level"] >= 10:
            extra = (" Magical Secrets lets you choose from the Bard, "
                     "Cleric, Druid and Wizard lists.")
        if g_cls() == "Warlock":
            extra = (f" Your Pact Magic slots are level {prof['max_level']}, "
                     "so you can prepare spells up to that level.")
        return ("Choose Your Prepared Spells",
                f"Choose exactly {limit} spells from {where}, up to level "
                f"{prof['max_level']}." + extra
                + (f" Always prepared, and not counted: {', '.join(always)}."
                   if always else ""),
                controls, collect)

    def g_arcanum_step(spec):
        saved = cc().get("arcanum", {})
        pickers = []
        controls = []
        for warlock_level, spell_level in arcanum_slots(data["level"]):
            names = spell_list("Warlock", spell_level)
            current = [saved[str(spell_level)]] if saved.get(
                str(spell_level)) in names else []
            ctl, get = multi_pick(
                [(f"Level {spell_level} spell (Warlock level {warlock_level})",
                  names)], current, 1, details=spell_info,
                notes=g_notes(skip={("arcanum", str(spell_level))}))
            pickers.append((spell_level, get))
            controls += ctl

        def collect():
            result = {}
            for spell_level, get in pickers:
                picked = get()
                if len(picked) != 1:
                    return f"Choose one level {spell_level} spell."
                result[str(spell_level)] = picked[0]
            cc()["arcanum"] = result
            return None

        return ("Mystic Arcanum",
                "Your patron grants you one powerful spell at each of these "
                "levels. You can cast each once per Long Rest without a "
                "spell slot.",
                controls, collect)

    # ---- Warlock invocations ----
    def range_feet(text):
        match = re.match(r"(\d+) feet", text or "")
        if match:
            return int(match.group(1))
        return 5 if text == "Touch" else 0

    def g_invocation_cantrips(kind):
        out = []
        for name in cc().get("cantrips", []):
            info = SPELLS.get(name)
            if not info:
                continue
            text = " ".join(info["text"]).lower()
            if info.get("role"):
                damage = info["role"] == "Damage"
            else:
                damage = bool(re.search(r"\d+d\d+ \w+ damage", text))
            if kind == "damage" and damage:
                out.append(name)
            elif kind == "attack_roll" and damage and "attack roll" in text:
                out.append(name)
            elif (kind == "damage_range" and damage
                  and range_feet(info["range"]) >= 10):
                out.append(name)
        return out

    def g_invocations_step(spec):
        listing = CLASS_DATA["Warlock"]["options"]["invocations"]
        by_name = {o["name"]: o for o in listing}
        count = class_row("Warlock", data["level"])["Eldritch Invocations"]
        saved = list(cc().get("invocations", []))
        dds = []
        rows = []
        for i in range(count):
            current = saved[i] if i < len(saved) and saved[i] in by_name else None
            dd = make_dropdown(f"Invocation {i + 1} *", list(by_name), current)
            blurb = ft.Text(option_summary(by_name[current]) if current else "",
                            italic=True, width=FIELD_W)

            def changed(e, dd=dd, blurb=blurb):
                blurb.value = (option_summary(by_name[dd.value])
                               if dd.value in by_name else "")
                page.update()

            on_pick(dd, changed)
            dds.append(dd)
            rows += [dd, blurb]

        def details_for(name):
            option = by_name[name]

            def build():
                width = FIELD_W - 30
                out = []
                if option.get("prerequisite"):
                    out.append(ft.Text("Needs: " + option["prerequisite"],
                                       width=width, italic=True))
                for para in option["text"].split("\n\n"):
                    out.append(ft.Text(para, width=width))
                return out

            return option_summary(option), build

        browse = [ft.Divider(),
                  ft.Text("All invocations (tap Details to read)", size=18,
                          weight=ft.FontWeight.BOLD)]
        for name in by_name:
            browse.append(with_details(
                ft.Text(name, weight=ft.FontWeight.W_500), details_for(name)))

        def collect():
            names = [dd.value for dd in dds]
            cc()["invocations"] = [n for n in names if n]
            if not all(names):
                return "Please choose every invocation."
            for index, name in enumerate(names):
                option = by_name[name]
                need_level, needs, cantrip = invocation_prereq(option)
                if need_level > data["level"]:
                    return f"{name} needs Warlock level {need_level}."
                for need in needs:
                    if need not in names:
                        return f"{name} needs the {need} invocation too."
                if cantrip and not g_invocation_cantrips(cantrip):
                    return (f"{name} needs a Warlock cantrip that deals "
                            "damage (and for Repelling Blast, one that uses "
                            "an attack roll). Go back and pick one such "
                            "cantrip, for example Eldritch Blast.")
                if (names.count(name) > 1
                        and "Repeatable" not in option["text"]):
                    return f"You can only take {name} once."
            # drop follow-up answers that no longer match
            kept = {}
            for i, value in cc().get("invocation_choices", {}).items():
                if int(i) < len(names):
                    kept[i] = value
            cc()["invocation_choices"] = kept
            extras = cc().get("extra_feats", {})
            for slot in list(extras):
                if slot not in g_lesson_slots():
                    extras.pop(slot)
            return None

        return ("Eldritch Invocations",
                f"Choose {count} invocation{'s' if count != 1 else ''}. "
                "Some have prerequisites (the pact ones are a good start: "
                "Pact of the Blade, Chain or Tome). You can take an "
                "invocation twice only if it says Repeatable.",
                rows + browse, collect)

    def g_invocation_cantrip_step(index):
        name = cc()["invocations"][index]
        kind = INVOCATION_CANTRIP_CHOICES[name]
        eligible = g_invocation_cantrips(kind)
        choices = cc().setdefault("invocation_choices", {})
        used = [v for i, v in choices.items()
                if i != str(index) and int(i) < len(cc()["invocations"])
                and cc()["invocations"][int(i)] == name
                and isinstance(v, str)]
        options = [c for c in eligible if c not in used]
        saved = choices.get(str(index))
        dd = make_dropdown("Cantrip *", options,
                           saved if saved in options else None)

        def collect():
            if not dd.value:
                return "Please choose a cantrip."
            choices[str(index)] = dd.value
            return None

        same = [i for i, n in enumerate(cc()["invocations"]) if n == name]
        tag = (f" ({same.index(index) + 1} of {len(same)})"
               if len(same) > 1 else "")
        return (f"{name}{tag}: Choose a Cantrip",
                "Pick one of your known Warlock cantrips that qualifies.",
                [dd], collect)

    def g_lesson_step(index):
        slot = f"lesson{index}"
        saved = slot_record(slot) or {}
        names = []
        if FEATS:
            taken = taken_feats(exclude=slot)
            caps = character_capabilities(exclude=slot)
            scores = dict(data.get("ability_scores", {}))
            names = [n for n, f in FEATS.items() if f["category"] == "Origin"
                     and feat_eligible(n, data["level"], scores, taken, caps)]
        dd = make_dropdown("Origin feat *", names,
                           saved.get("feat") if saved.get("feat") in names
                           else None)
        detail = ft.Column(feat_block(dd.value) if dd.value in names else [],
                           spacing=4)

        def changed(e):
            detail.controls = feat_block(dd.value) if dd.value in names else []
            page.update()

        on_pick(dd, changed)

        def collect():
            if not dd.value:
                return "Please choose an Origin feat."
            keep = saved.get("choices", {}) if saved.get(
                "feat") == dd.value else {}
            cc().setdefault("extra_feats", {})[slot] = {
                "feat": dd.value, "choices": keep, "fixed": [],
                "abilities": [], "label": "Lessons of the First Ones"}
            return None

        return ("Lessons of the First Ones",
                "This invocation gives you an Origin feat of your choice.",
                [dd, detail], collect)

    def g_tome_step(index):
        choices = cc().setdefault("invocation_choices", {})
        saved = choices.get(str(index)) if isinstance(
            choices.get(str(index)), dict) else {}
        cantrips = sorted(n for n, i in SPELLS.items() if i["level"] == 0)
        rituals = sorted(n for n, i in SPELLS.items()
                         if i["level"] == 1 and "Ritual" in i["casting_time"])
        notes = g_notes(skip={("tome", str(index))})
        c_controls, c_chosen = multi_pick(
            [("Cantrips (any class)", cantrips)], saved.get("cantrips"), 3,
            details=spell_info, role_of=spell_role, notes=notes)
        r_controls, r_chosen = multi_pick(
            [("Level 1 Ritual spells (any class)", rituals)],
            saved.get("rituals"), 2, details=spell_info, notes=notes)

        def collect():
            picked_c = c_chosen()
            picked_r = r_chosen()
            choices[str(index)] = {"cantrips": picked_c, "rituals": picked_r}
            if len(picked_c) != 3 or len(picked_r) != 2:
                return ("Choose exactly 3 cantrips and 2 ritual spells "
                        f"(you have {len(picked_c)} and {len(picked_r)}).")
            return None

        return ("Pact of the Tome: Book of Shadows",
                "Your book holds three cantrips and two level 1 Ritual "
                "spells from any class's list. They count as Warlock spells "
                "for you.",
                c_controls + [ft.Divider()] + r_controls, collect)

    # ---- putting the screens in order ----
    def g_spec_steps(spec):
        kind = spec["type"]
        key = spec["key"]
        if kind == "fighting_style":
            steps = [lambda sp=spec: g_fighting_style_step(sp)]
            rec = slot_record(key)
            if rec and rec.get("alt"):
                steps.append(lambda sp=spec: g_alt_cantrips_step(sp))
            elif rec and rec.get("feat"):
                steps += feat_choice_steps(key)
            return steps
        if kind == "invocations":
            steps = [lambda sp=spec: g_invocations_step(sp)]
            for index, name in enumerate(cc().get("invocations", [])):
                if name in INVOCATION_CANTRIP_CHOICES:
                    steps.append(lambda i=index: g_invocation_cantrip_step(i))
                elif name == "Lessons of the First Ones":
                    steps.append(lambda i=index: g_lesson_step(i))
                    steps += feat_choice_steps(f"lesson{index}")
                elif name == "Pact of the Tome":
                    steps.append(lambda i=index: g_tome_step(i))
            return steps
        if kind == "arcanum":
            return [lambda sp=spec: g_arcanum_step(sp)]
        builders = {"cards": g_cards_step, "weapons": g_weapons_step,
                    "expertise": g_expertise_step,
                    "skills": g_extra_skills_step,
                    "skill_tool": g_skill_tool_step,
                    "languages": g_languages_step,
                    "tools": g_tools_step,
                    "options": g_options_step,
                    "beasts": g_beasts_step}
        return [lambda sp=spec, b=builders[kind]: b(sp)]

    def g_steps_before():
        level = data["level"]
        specs = g_specs()
        steps = [g_skills_step]
        if background_skill_dups():
            steps.append(g_bg_swap_step)
        later = ("expertise", "beasts")
        for spec in specs:
            if (not spec.get("sub") and not spec.get("after_cantrips")
                    and spec["type"] not in later + ("arcanum",)):
                steps += g_spec_steps(spec)
        if level >= SUBCLASS_LEVEL:
            steps.append(g_subclass_step)
            for spec in specs:
                if spec.get("sub") and spec["type"] not in later:
                    steps += g_spec_steps(spec)
        for spec in specs:
            if spec["type"] in later:
                steps += g_spec_steps(spec)
        prof = g_profile()
        if prof and prof["cantrips"]:
            steps.append(g_cantrips_step)
        for spec in specs:
            if spec.get("after_cantrips"):
                steps += g_spec_steps(spec)
        if prof and prof["prepared"]:
            if prof["kind"] == "wizard":
                steps.append(g_spellbook_step)
            steps.append(g_prepared_step)
        for spec in specs:
            if spec["type"] == "arcanum":
                steps += g_spec_steps(spec)
        return steps

    def g_steps_after():
        level = data["level"]
        steps = []
        for lv in asi_levels(g_cls()):
            if level >= lv:
                steps.append(lambda lv=lv: asi_step(lv))
                steps += feat_choice_steps(f"asi{lv}")
        if level >= EPIC_BOON_LEVEL:
            steps.append(boon_step)
            steps += feat_choice_steps("boon")
        return steps

    # ---- what gets saved / shown ----
    def g_relevant_choices():
        level = data["level"]
        picked = cc()
        out = {}
        for key in ("skills", "other_skills"):
            if key in picked:
                out[key] = picked[key]
        if level >= SUBCLASS_LEVEL and "subclass" in picked:
            out["subclass"] = picked["subclass"]
        styles = {}
        for spec in g_specs():
            key = spec["key"]
            if spec["type"] == "fighting_style":
                if key in picked.get("fighting_styles", {}):
                    styles[key] = picked["fighting_styles"][key]
            elif spec["type"] == "invocations":
                for name in ("invocations", "invocation_choices",
                             "extra_feats"):
                    if name in picked:
                        out[name] = picked[name]
            elif spec["type"] == "arcanum":
                have = {str(sl) for _, sl in arcanum_slots(level)}
                chosen = {k: v for k, v in picked.get("arcanum", {}).items()
                          if k in have}
                if chosen:
                    out["arcanum"] = chosen
            elif key in picked:
                out[key] = picked[key]
        if styles:
            out["fighting_styles"] = styles
        for key in ("cantrips", "prepared_spells", "spellbook"):
            if key in picked:
                out[key] = picked[key]
        asi = {lv: entry for lv, entry in picked.get("asi", {}).items()
               if int(lv) <= level}
        if asi:
            out["asi"] = asi
        if level >= EPIC_BOON_LEVEL and "epic_boon" in picked:
            out["epic_boon"] = picked["epic_boon"]
            if "epic_boon_rec" in picked:
                out["epic_boon_rec"] = picked["epic_boon_rec"]
        return out

    def g_format(value):
        if isinstance(value, dict):
            return "; ".join(f"{k.replace('_', ' ')}: {g_format(v)}"
                             for k, v in value.items())
        if isinstance(value, list):
            return ", ".join(g_format(v) for v in value)
        return str(value)

    def g_review_lines():
        level = data["level"]
        picked = g_relevant_choices()
        prof = g_profile()
        lines = [("Saving throws", ", ".join(CLASS_SAVES.get(g_cls(), [])))]
        lines.append(("Skills", ", ".join(picked.get("skills", [])) or "-"))
        fixed_tools = CLASS_DATA[g_cls()].get("tools", "")
        if fixed_tools and not fixed_tools.startswith("Choose"):
            lines.append(("Tool proficiencies", fixed_tools))
        if picked.get("other_skills"):
            lines.append(("Skills from background/species",
                          ", ".join(picked["other_skills"])))
        if "subclass" in picked:
            lines.append(("Subclass", picked["subclass"]))
        for spec in g_specs():
            key = spec["key"]
            title = spec.get("title", key).replace("Level ", "L")
            if spec["type"] == "fighting_style":
                rec = picked.get("fighting_styles", {}).get(key)
                if rec and rec.get("alt"):  # feats are listed with the feats
                    lines.append((title, f"{rec['alt']}: "
                                  + ", ".join(rec.get("cantrips", []))))
            elif spec["type"] == "invocations":
                names = picked.get("invocations", [])
                lines.append(("Eldritch Invocations", ", ".join(names)))
                for index, value in sorted(
                        picked.get("invocation_choices", {}).items(),
                        key=lambda kv: int(kv[0])):
                    lines.append((f"  {names[int(index)]}", g_format(value)))
            elif spec["type"] == "arcanum":
                if picked.get("arcanum"):
                    lines.append(("Mystic Arcanum", ", ".join(
                        f"L{k}: {v}" for k, v in sorted(
                            picked["arcanum"].items()))))
            elif key in picked:
                lines.append((title, g_format(picked[key])))
        if prof:
            lines.append(("Spellcasting ability", prof["ability"]))
            lines.append(("Spell slots", ", ".join(
                f"level {k} x{v}" for k, v in sorted(prof["slots"].items(),
                                                     key=lambda kv: int(kv[0])))
                or "-"))
            fixed = prof["fixed_cantrips"] + g_free_cantrips()
            lines.append(("Cantrips", ", ".join(
                fixed + picked.get("cantrips", [])) or "-"))
            if prof["kind"] == "wizard":
                lines.append(("Spellbook",
                              ", ".join(picked.get("spellbook", [])) or "-"))
            lines.append(("Prepared spells",
                          ", ".join(picked.get("prepared_spells", [])) or "-"))
        always = [n for n in g_always() if n not in ALL_CANTRIPS]
        if always:
            lines.append(("Always prepared", ", ".join(always)))
        for lv in sorted(picked.get("asi", {}), key=int):
            if picked["asi"][lv]["type"] != "feat":
                lines.append((f"Level {lv} improvement",
                              describe_asi(picked["asi"][lv])))
        lines.append(("Class features", ", ".join(
            class_feature_names(g_cls(), g_sub(), level))))
        return lines

    def g_record_extras():
        prof = g_profile()
        extra = {"saving_throws": CLASS_SAVES.get(g_cls(), []),
                 "subclass": g_sub(),
                 "class_features": class_feature_names(g_cls(), g_sub(),
                                                       data["level"])}
        if prof:
            extra["spellcasting"] = {
                "ability": prof["ability"], "slots": prof["slots"],
                "fixed_cantrips": prof["fixed_cantrips"]}
        return extra

    # ---- 6 & 7. Starting equipment (class first, then background) ----
    # kind is "class" or "background". Every option is shown as a card that
    # lists exactly what you get, and you tap the one you want.
    def equipment_step(kind):
        key = f"{kind}_equipment"
        saved = data.get(key, {})

        if kind == "class":
            options = CLASS_EQUIPMENT.get(data.get("class"), [])
            title = "Starting Equipment: Class"
            subtitle = (f"Your {data.get('class', 'class')} starts with a choice "
                        "of gear or gold. Required: tap the option you want.")
        else:
            entry = BACKGROUND_EQUIPMENT.get(data.get("background"))
            options = ([("A", entry[0], entry[1]),
                        ("B", "", BACKGROUND_GOLD_INSTEAD)] if entry else [])
            title = "Starting Equipment: Background"
            subtitle = (f"Your {data.get('background', 'background')} background "
                        "adds more gear, or you can take gold instead. "
                        "Required: tap the option you want.")

        valid_ids = [letter for letter, _, _ in options] + ["manual"]
        selected = {"id": saved.get("option") if saved.get("option") in valid_ids
                    else None}
        markers = {}

        was_manual = saved.get("option") == "manual"
        manual_items = ft.TextField(
            label="Your equipment (one item per line)", width=FIELD_W - 40,
            multiline=True, min_lines=3, max_lines=8,
            value=saved.get("items", "") if was_manual else "",
        )
        manual_gold = number_field(
            "Gold (GP), optional", width=220,
            value=str(saved["gold"]) if was_manual and saved.get("gold") else "",
        )
        manual_box = ft.Column([manual_items, manual_gold],
                               visible=selected["id"] == "manual")

        def select(option_id):
            selected["id"] = option_id
            for oid, marker in markers.items():
                marker.visible = oid == option_id
            manual_box.visible = option_id == "manual"
            page.update()

        def make_card(option_id, heading, body_controls):
            marker = ft.Text("Selected", weight=ft.FontWeight.BOLD, color="green",
                             visible=selected["id"] == option_id)
            markers[option_id] = marker
            return ft.Card(content=ft.Container(
                padding=14, width=FIELD_W,
                content=ft.Column([
                    ft.Row([ft.Text(heading, size=18, weight=ft.FontWeight.BOLD),
                            marker], spacing=10),
                    *body_controls,
                    PrimaryButton("Choose this", width=160, height=44,
                                  on_click=lambda e, oid=option_id: select(oid)),
                ], spacing=8),
            ))

        cards = []
        for letter, items, gold in options:
            if items:
                pack_lines = [
                    ft.Text(f"Inside the {name}: {contents}", italic=True,
                            width=FIELD_W - 30)
                    for name, contents in packs_in(items).items()
                ]
                cards.append(make_card(letter, f"Option {letter}: starting gear", [
                    ft.Text(items, width=FIELD_W - 30),
                    *pack_lines,
                    ft.Text(f"Plus {gold} GP", italic=True),
                ]))
            else:
                cards.append(make_card(letter, f"Option {letter}: gold only", [
                    ft.Text(f"{gold} GP to spend on your own gear.",
                            width=FIELD_W - 30),
                ]))
        cards.append(make_card("manual", "I'll enter my own", [
            ft.Text("Already have your gear? Type it in.", italic=True),
            manual_box,
        ]))

        def collect():
            if selected["id"] is None:
                data.pop(key, None)
                return "Please tap one of the options."

            if selected["id"] == "manual":
                items = (manual_items.value or "").strip()
                gold_text = (manual_gold.value or "").strip()
                gold = whole_number(gold_text, 0, 1000000) if gold_text else 0
                data[key] = {"option": "manual", "items": items,
                             "gold": gold or 0}
                if gold is None:
                    return "Gold must be a whole number."
                if not items and not gold:
                    return ("Type your equipment or a gold amount, "
                            "or choose another option.")
                return None

            for letter, items, gold in options:
                if letter == selected["id"]:
                    data[key] = {"option": letter, "items": items, "gold": gold,
                                 "packs": packs_in(items)}
            return None

        return title, subtitle, cards, collect

    def step_class_equipment():
        return equipment_step("class")

    def step_background_equipment():
        return equipment_step("background")

    # ---- generic "several optional text boxes" step ----
    def fields_step(key, title, subtitle, labels, multiline=False, numeric=None):
        numeric = numeric or {}  # saved name -> label, for number-only boxes
        saved = data.get(key, {})
        extra = {"multiline": True, "min_lines": 3, "max_lines": 8} if multiline else {}
        boxes = {}
        for label in labels:
            current = str(saved.get(label, ""))
            if label in numeric:
                boxes[label] = number_field(numeric[label], value=current)
            else:
                boxes[label] = ft.TextField(label=label, width=FIELD_W,
                                            value=current, **extra)

        def collect():
            values = {}
            error = None
            for label, box in boxes.items():
                text = (box.value or "").strip()
                if label in numeric and text:
                    number = whole_number(text, 0, 10**9)
                    if number is None:
                        error = error or f"{label} must be a whole number (digits only)."
                        values[label] = text
                    else:
                        values[label] = number
                else:
                    values[label] = text
            data[key] = values
            return error

        return title, subtitle, list(boxes.values()), collect

    # ---- 7. Character details ----
    def step_details():
        saved = data.get("character_details", {})
        alignment = make_dropdown("Alignment", ALIGNMENTS, saved.get("Alignment"))
        faith = ft.TextField(label="Faith", width=FIELD_W,
                             value=saved.get("Faith", ""))
        lifestyle = make_dropdown("Lifestyle", LIFESTYLES, saved.get("Lifestyle"))

        def collect():
            data["character_details"] = {
                "Alignment": alignment.value or "",
                "Faith": (faith.value or "").strip(),
                "Lifestyle": lifestyle.value or "",
            }
            return None

        return ("Character Details",
                "Alignment, faith and lifestyle. All optional, so skip any you like.",
                [alignment, faith, lifestyle], collect)

    # ---- 8. Physical characteristics ----
    def step_physical():
        return fields_step(
            "physical_characteristics", "Physical Characteristics",
            "What does your character look like? All optional, but height, "
            "weight and age must be numbers if you fill them in.",
            ["Hair", "Skin", "Eyes", "Height", "Weight", "Age", "Gender"],
            numeric=PHYSICAL_NUMBERS,
        )

    # ---- 9. Personal characteristics ----
    def step_personal():
        return fields_step(
            "personal_characteristics", "Personal Characteristics",
            "What makes your character tick? All optional.",
            ["Personality", "Ideals", "Bonds", "Flaws"], multiline=True,
        )

    # ---- 10. Notes ----
    def step_notes():
        return fields_step(
            "notes", "Notes",
            "Anything else worth remembering. All optional.",
            ["Organizations", "Allies", "Enemies", "Backstory", "Other"],
            multiline=True,
        )

    # ---- Review and save ----
    def step_review():
        level = data.get("level", 1)
        scores = final_scores()
        score_text = "   ".join(
            f"{abbr} {scores.get(abbr, 10)} ({signed(modifier(scores.get(abbr, 10)))})"
            for _, abbr in ABILITIES
        )

        def describe(entry):
            if not entry:
                return "-"
            parts = []
            if entry.get("items"):
                parts.append(entry["items"])
            if entry.get("gold"):
                parts.append(f"{entry['gold']} GP")
            return "; ".join(parts) or "-"

        total_gold = sum(data.get(k, {}).get("gold", 0)
                         for k in ("class_equipment", "background_equipment"))

        lines = [
            ("Name", data.get("name", "")),
            ("Class", f"{data.get('class', '')}, level {level}"),
            ("Species", data.get("species", "")),
            ("Background", data.get("background", "")),
            ("Proficiency bonus", signed(prof_bonus(level))),
            ("Ability scores", score_text),
        ]
        if data.get("background_bonus"):
            lines.append(("Background bonus", ", ".join(
                f"+{v} {a}" for a, v in data["background_bonus"].items())))
        if bg_info():
            lines.append(("Background skills", ", ".join(background_skills())))
            lines.append(("Background tool", data.get("background_tool")
                          or bg_info()["tool"] or "-"))

        facts = species_summary()
        if facts:
            lines.append(("Size and speed",
                          f"{facts['size']}, {facts['speed']} feet"))
            for key, value in facts["choices"].items():
                lines.append((f"Species: {key.replace('_', ' ')}", value))
            if facts["cantrips"]:
                lines.append(("Species cantrips", ", ".join(facts["cantrips"])))
            if facts["spells"]:
                lines.append(("Species spells (always prepared)",
                              ", ".join(facts["spells"])))
            lines.append(("Species traits", ", ".join(facts["traits"])))

        for slot, rec in active_feat_records():
            lines.append((slot_label(slot), feat_summary(rec)))

        picked = relevant_choices()
        if is_generic():
            lines += g_review_lines()

        lines += [
            ("Class equipment", describe(data.get("class_equipment"))),
            ("Background equipment", describe(data.get("background_equipment"))),
            ("Total starting gold", f"{total_gold} GP"),
        ]
        controls = [ft.Text(f"{label}: {value}", size=16, width=FIELD_W)
                    for label, value in lines]
        controls.append(ft.Text(
            "Your details, physical characteristics, personal characteristics "
            "and notes are saved too.", italic=True, width=FIELD_W))

        def collect():
            SAVE_FOLDER.mkdir(parents=True, exist_ok=True)
            path = SAVE_FOLDER / f"{safe_filename(data['name'])}.json"
            if path.exists():
                return (f"A character named '{path.stem}' already exists. "
                        "Go back and change the name.")
            record = dict(data)
            record["class_choices"] = relevant_choices()
            record["always_prepared_spells"] = (
                g_always() if is_generic() else [])
            if is_generic():
                record.update(g_record_extras())
            if facts:
                record["species_choices"] = facts["choices"]
                record["species_details"] = {
                    "size": facts["size"], "speed": facts["speed"],
                    "cantrips": facts["cantrips"], "spells": facts["spells"],
                    "traits": facts["traits"]}
            record["feats"] = [
                {"source": slot_label(slot), "feat": rec["feat"],
                 "ability_increase": rec.get("abilities", []),
                 "choices": rec.get("choices", {})}
                for slot, rec in active_feat_records()]
            record["feat_spells"] = feat_spell_sources()
            record["hit_die"] = CLASSES[data["class"]][0]
            record["proficiency_bonus"] = prof_bonus(level)
            record["ability_scores_base"] = dict(data["ability_scores"])
            record["background_skills"] = background_skills()
            record["background_tool"] = (data.get("background_tool")
                                         or (bg_info() or {}).get("tool"))
            record["ability_scores"] = final_scores()
            record["starting_gold"] = total_gold
            path.write_text(json.dumps(record, indent=2), encoding="utf-8")
            nav["saved_path"] = path
            return None

        return ("Review Your Character", "Everything look right?",
                controls, collect)

    def build_steps():
        """The list of screens, which changes with your class and level."""
        steps = [step_name, step_class, step_level]
        # Species comes first so the spell screens can tell you which spells
        # your species already gave you.
        steps += [step_species] + species_steps() + feat_choice_steps("human")
        # The background (and its Origin feat) also comes before the class
        # spell screens, so they can warn about spells you already have.
        steps += [step_background] + feat_choice_steps("background")
        if background_needs_tool():
            steps.append(step_background_tool)
        if is_generic():
            steps += g_steps_before()
        steps += [step_abilities, step_background_bonus]
        if is_generic():
            steps += g_steps_after()
        steps += [step_class_equipment, step_background_equipment,
                  step_details, step_physical, step_personal, step_notes,
                  step_review]
        return steps

    # ======================================================================
    # WIZARD SCREEN (shows one step at a time)
    # ======================================================================

    def start_wizard(e=None):
        data.clear()
        nav["step"] = 0
        show(wizard_screen)

    def wizard_screen():
        steps = build_steps()
        index = min(nav["step"], len(steps) - 1)
        nav["step"] = index
        total = len(steps)
        is_last = index == total - 1
        title, subtitle, controls, collect = steps[index]()
        error_text = ft.Text("", color="red", width=FIELD_W)

        def go_next(e):
            error = collect()
            if error:
                error_text.value = error
                page.update()
                return
            if is_last:
                show(done_screen)
            else:
                nav["step"] += 1
                show(wizard_screen)

        def go_back(e):
            if not is_last:
                collect()  # remember what was typed; ignore any error
            if index == 0:
                show(start_screen)
            else:
                nav["step"] -= 1
                show(wizard_screen)

        return [
            ft.Text(f"Step {index + 1} of {total}", italic=True),
            ft.ProgressBar(value=(index + 1) / total, width=FIELD_W),
            ft.Container(height=10),
            ft.Text(title, size=28, weight=ft.FontWeight.BOLD),
            ft.Text(subtitle, italic=True, width=FIELD_W),
            ft.Container(height=10),
            *controls,
            error_text,
            ft.Row(
                [
                    big_button("Back", go_back, width=150),
                    big_button("Save character" if is_last else "Next",
                               go_next, width=190),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
        ]

    def done_screen():
        return [
            ft.Container(height=40),
            ft.Text("Character saved!", size=28, weight=ft.FontWeight.BOLD),
            ft.Text(str(nav["saved_path"]), width=FIELD_W),
            ft.Container(height=20),
            big_button("Back to start", lambda e: show(start_screen)),
        ]

    def on_resize(e=None):
        """Re-fit the character sheet when the window changes size.
        Only the sheet is redrawn, so nothing typed elsewhere is lost."""
        if nav.get("screen") is not sheet_screen:
            return
        if abs(avail_width() - nav.get("drawn_width", 0)) < 40:
            return
        try:
            show(sheet_screen)
        except Exception:
            pass

    for hook in ("on_resize", "on_resized"):
        try:
            setattr(page, hook, on_resize)
        except Exception:
            pass

    show(start_screen)


if __name__ == "__main__":
    run = getattr(ft, "run", None) or ft.app
    run(main)