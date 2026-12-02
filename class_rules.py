"""
Rules data for all twelve classes.

Most class information (tables, features, spell lists, subclasses) is read from
classes.json, which was built from your handbook text.  This file holds the few
things that are NOT in the class chapters you supplied, plus the list of
creation-time decisions each class makes.

CHECK AGAINST YOUR HANDBOOK (written from memory of the 2024 rules, because the
Equipment and Species/Background chapters weren't supplied):
  - WEAPONS and MASTERY_TEXT   (Equipment chapter)
  - LANGUAGES                  (chapter 2)
  - ARTISAN_TOOLS, MUSICAL_INSTRUMENTS (Equipment chapter)
  - ALL_SKILLS                 (standard skill list)
"""

ALL_SKILLS = [
    "Acrobatics", "Animal Handling", "Arcana", "Athletics", "Deception",
    "History", "Insight", "Intimidation", "Investigation", "Medicine",
    "Nature", "Perception", "Performance", "Persuasion", "Religion",
    "Sleight of Hand", "Stealth", "Survival",
]

LANGUAGES = [
    "Common Sign Language", "Draconic", "Dwarvish", "Elvish", "Giant",
    "Gnomish", "Goblin", "Halfling", "Orc",
    "Abyssal", "Celestial", "Deep Speech", "Druidic", "Infernal",
    "Primordial", "Sylvan", "Undercommon",
]

MUSICAL_INSTRUMENTS = [
    "Bagpipes", "Drum", "Dulcimer", "Flute", "Horn", "Lute", "Lyre",
    "Pan Flute", "Shawm", "Viol",
]

ARTISAN_TOOLS = [
    "Alchemist's Supplies", "Brewer's Supplies", "Calligrapher's Supplies",
    "Carpenter's Tools", "Cartographer's Tools", "Cobbler's Tools",
    "Cook's Utensils", "Glassblower's Tools", "Jeweler's Tools",
    "Leatherworker's Tools", "Mason's Tools", "Painter's Supplies",
    "Potter's Tools", "Smith's Tools", "Tinker's Tools", "Weaver's Tools",
    "Woodcarver's Tools",
]

# name: (category, melee or ranged, damage, properties, mastery)
WEAPONS = {
    # Simple melee
    "Club": ("Simple", "Melee", "1d4 Bludgeoning", "Light", "Slow"),
    "Dagger": ("Simple", "Melee", "1d4 Piercing", "Finesse, Light, Thrown (range 20/60)", "Nick"),
    "Greatclub": ("Simple", "Melee", "1d8 Bludgeoning", "Two-Handed", "Push"),
    "Handaxe": ("Simple", "Melee", "1d6 Slashing", "Light, Thrown (range 20/60)", "Vex"),
    "Javelin": ("Simple", "Melee", "1d6 Piercing", "Thrown (range 30/120)", "Slow"),
    "Light Hammer": ("Simple", "Melee", "1d4 Bludgeoning", "Light, Thrown (range 20/60)", "Nick"),
    "Mace": ("Simple", "Melee", "1d6 Bludgeoning", "", "Sap"),
    "Quarterstaff": ("Simple", "Melee", "1d6 Bludgeoning", "Versatile (1d8)", "Topple"),
    "Sickle": ("Simple", "Melee", "1d4 Slashing", "Light", "Nick"),
    "Spear": ("Simple", "Melee", "1d6 Piercing", "Thrown (range 20/60), Versatile (1d8)", "Sap"),
    # Simple ranged
    "Dart": ("Simple", "Ranged", "1d4 Piercing", "Finesse, Thrown (range 20/60)", "Vex"),
    "Light Crossbow": ("Simple", "Ranged", "1d8 Piercing", "Ammunition (range 80/320), Loading, Two-Handed", "Slow"),
    "Shortbow": ("Simple", "Ranged", "1d6 Piercing", "Ammunition (range 80/320), Two-Handed", "Vex"),
    "Sling": ("Simple", "Ranged", "1d4 Bludgeoning", "Ammunition (range 30/120)", "Slow"),
    # Martial melee
    "Battleaxe": ("Martial", "Melee", "1d8 Slashing", "Versatile (1d10)", "Topple"),
    "Flail": ("Martial", "Melee", "1d8 Bludgeoning", "", "Sap"),
    "Glaive": ("Martial", "Melee", "1d10 Slashing", "Heavy, Reach, Two-Handed", "Graze"),
    "Greataxe": ("Martial", "Melee", "1d12 Slashing", "Heavy, Two-Handed", "Cleave"),
    "Greatsword": ("Martial", "Melee", "2d6 Slashing", "Heavy, Two-Handed", "Graze"),
    "Halberd": ("Martial", "Melee", "1d10 Slashing", "Heavy, Reach, Two-Handed", "Cleave"),
    "Lance": ("Martial", "Melee", "1d10 Piercing", "Heavy, Reach, Two-Handed (unless mounted)", "Topple"),
    "Longsword": ("Martial", "Melee", "1d8 Slashing", "Versatile (1d10)", "Sap"),
    "Maul": ("Martial", "Melee", "2d6 Bludgeoning", "Heavy, Two-Handed", "Topple"),
    "Morningstar": ("Martial", "Melee", "1d8 Piercing", "", "Sap"),
    "Pike": ("Martial", "Melee", "1d10 Piercing", "Heavy, Reach, Two-Handed", "Push"),
    "Rapier": ("Martial", "Melee", "1d8 Piercing", "Finesse", "Vex"),
    "Scimitar": ("Martial", "Melee", "1d6 Slashing", "Finesse, Light", "Nick"),
    "Shortsword": ("Martial", "Melee", "1d6 Piercing", "Finesse, Light", "Vex"),
    "Trident": ("Martial", "Melee", "1d8 Piercing", "Thrown (range 20/60), Versatile (1d10)", "Topple"),
    "War Pick": ("Martial", "Melee", "1d8 Piercing", "Versatile (1d10)", "Sap"),
    "Warhammer": ("Martial", "Melee", "1d8 Bludgeoning", "Versatile (1d10)", "Push"),
    "Whip": ("Martial", "Melee", "1d4 Slashing", "Finesse, Reach", "Slow"),
    # Martial ranged
    "Blowgun": ("Martial", "Ranged", "1 Piercing", "Ammunition (range 25/100), Loading", "Vex"),
    "Hand Crossbow": ("Martial", "Ranged", "1d6 Piercing", "Ammunition (range 30/120), Light, Loading", "Vex"),
    "Heavy Crossbow": ("Martial", "Ranged", "1d10 Piercing", "Ammunition (range 100/400), Heavy, Loading, Two-Handed", "Push"),
    "Longbow": ("Martial", "Ranged", "1d8 Piercing", "Ammunition (range 150/600), Heavy, Two-Handed", "Slow"),
    "Musket": ("Martial", "Ranged", "1d12 Piercing", "Ammunition (range 40/120), Loading, Two-Handed", "Slow"),
    "Pistol": ("Martial", "Ranged", "1d10 Piercing", "Ammunition (range 30/90), Loading", "Vex"),
}

MASTERY_TEXT = {
    "Cleave": "If you hit a creature with a melee attack roll using this "
              "weapon, you can make a melee attack roll with the weapon "
              "against a second creature within 5 feet of the first that is "
              "also within your reach. On a hit, the second creature takes "
              "the weapon's damage, but don't add your ability modifier to "
              "that damage unless that modifier is negative. You can make "
              "this extra attack only once per turn.",
    "Graze": "If your attack roll with this weapon misses a creature, you "
             "can deal damage to that creature equal to the ability modifier "
             "you used to make the attack roll. This damage is the same type "
             "dealt by the weapon, and the damage can be increased only by "
             "increasing the ability modifier.",
    "Nick": "When you make the extra attack of the Light property, you can "
            "make it as part of the Attack action instead of as a Bonus "
            "Action. You can make this extra attack only once per turn.",
    "Push": "If you hit a creature with this weapon, you can push the "
            "creature up to 10 feet straight away from yourself if it is "
            "Large or smaller.",
    "Sap": "If you hit a creature with this weapon, that creature has "
           "Disadvantage on its next attack roll before the start of your "
           "next turn.",
    "Slow": "If you hit a creature with this weapon and deal damage to it, "
            "you can reduce its Speed by 10 feet until the start of your "
            "next turn. If the creature is hit more than once by weapons "
            "that have this property, the Speed reduction doesn't exceed "
            "10 feet.",
    "Topple": "If you hit a creature with this weapon, you can force the "
              "creature to make a Constitution saving throw (DC 8 plus the "
              "ability modifier used to make the attack roll and your "
              "Proficiency Bonus). On a failed save, the creature has the "
              "Prone condition.",
    "Vex": "If you hit a creature with this weapon and deal damage to it, "
           "you have Advantage on your next attack roll against that "
           "creature before the end of your next turn.",
}

# Which weapons each class may pick for Weapon Mastery.
#   "melee"  = Simple or Martial Melee weapons
#   "any"    = any Simple or Martial weapon
#   "light_or_finesse" = Simple weapons, plus Martial weapons that have the
#                        Finesse or Light property
MASTERY_POOLS = {
    "Barbarian": "melee",
    "Fighter": "any",
    "Paladin": "any",
    "Ranger": "any",
    "Rogue": "light_or_finesse",
}

# The five saving-throw words used in classes.json -> abbreviations.
ABILITY_ABBR = {"Strength": "STR", "Dexterity": "DEX", "Constitution": "CON",
                "Intelligence": "INT", "Wisdom": "WIS", "Charisma": "CHA"}

SPELLCASTING_ABILITY = {
    "Bard": "CHA", "Cleric": "WIS", "Druid": "WIS", "Paladin": "CHA",
    "Ranger": "WIS", "Sorcerer": "CHA", "Warlock": "CHA", "Wizard": "INT",
    "Eldritch Knight": "INT", "Arcane Trickster": "INT",
}

# Level at which each class picks its subclass (all 3 in the 2024 rules).
SUBCLASS_LEVEL = 3

# Spells a class always has prepared from a class feature (not a subclass).
CLASS_ALWAYS_PREPARED = {"Ranger": ["Hunter's Mark"],
                         "Druid": ["Speak with Animals"]}

# Spells a subclass feature gives you that are not in a spell table.
SUBCLASS_BONUS_SPELLS = {
    "Circle of the Stars": ["Guidance", "Guiding Bolt"],   # Star Map
}

# Circle of the Land: the damage type you resist at level 10, by land.
LAND_RESISTANCE = {"Arid": "Fire", "Polar": "Cold", "Temperate": "Lightning",
                   "Tropical": "Poison"}

# Wild Shape known forms: Druid level -> (forms known, max CR, can fly)
WILD_SHAPE_FORMS = {2: (4, "1/4", False), 4: (6, "1/2", False),
                    8: (8, "1", True)}
SUGGESTED_FORMS = ["Rat", "Riding Horse", "Spider", "Wolf"]

# Level at which every class gets its Epic Boon.
EPIC_BOON_LEVEL = 19

SPELL_LEVEL_HEADINGS = {0: "Cantrips", 1: "1st-level spells",
                        2: "2nd-level spells", 3: "3rd-level spells"}


def spell_heading(level):
    return SPELL_LEVEL_HEADINGS.get(level, f"{level}th-level spells")

# Which spell lists the Third-caster subclasses use.
SUBCLASS_SPELL_CASTERS = {
    "Eldritch Knight": {"class": "Fighter", "list": "Wizard", "cantrips": 2,
                        "cantrip_bonus_at": 10, "fixed_cantrips": []},
    "Arcane Trickster": {"class": "Rogue", "list": "Wizard", "cantrips": 2,
                         "cantrip_bonus_at": 10,
                         "fixed_cantrips": ["Mage Hand"]},
}

# Draconic Sorcerer damage types (text of Elemental Affinity).
ELEMENTAL_AFFINITY_TYPES = ["Acid", "Cold", "Fire", "Lightning", "Poison"]

PRIMAL_COMPANIONS = [
    ("Beast of the Land", ["Speed 40 ft., Climb 40 ft.",
                           "Charges into a target for extra damage and can "
                           "knock it Prone."]),
    ("Beast of the Sea", ["Speed 5 ft., Swim 60 ft.",
                          "Can grapple and hold a target."]),
    ("Beast of the Sky", ["Speed 10 ft., Fly 60 ft.",
                          "Flies around the battlefield and can pull "
                          "attackers off balance."]),
]

# ---------------------------------------------------------------------------
# DECISIONS
# What each class chooses while building a character.  Each decision:
#   key     where the answer is stored
#   type    cards | weapons | expertise | skills | skill_tool | languages |
#           options | fighting_style | beasts | invocations | arcanum
#   level   the class level it appears at
#   sub     (optional) only for this subclass
#   count   an int, or {"table": "<column>", "default": n}, or
#           {"steps": {level: total}}
# ---------------------------------------------------------------------------

DECISIONS = {
    "Barbarian": [
        {"key": "weapon_mastery", "type": "weapons", "level": 1,
         "title": "Weapon Mastery",
         "count": {"table": "Weapon Mastery", "default": 2}},
        {"key": "primal_knowledge", "type": "skills", "level": 3,
         "title": "Level 3: Primal Knowledge", "count": 1, "pool": "class",
         "subtitle": "You gain proficiency in one more skill from the "
                     "Barbarian skill list."},
        {"key": "aspect_of_the_wilds", "type": "cards", "level": 6,
         "sub": "Path of the Wild Heart", "title": "Level 6: Aspect of the Wilds",
         "from_feature": "Aspect of the Wilds"},
    ],
    "Bard": [
        {"key": "tool_proficiencies", "type": "tools", "level": 1,
         "count": 3, "pool": "instruments",
         "title": "Musical Instrument Proficiencies"},
        {"key": "expertise_2", "type": "expertise", "level": 2, "count": 2,
         "title": "Level 2: Expertise"},
        {"key": "bonus_proficiencies", "type": "skills", "level": 3,
         "sub": "College of Lore", "count": 3, "pool": "any",
         "title": "College of Lore: Bonus Proficiencies",
         "subtitle": "You gain proficiency with three more skills of your "
                     "choice."},
        {"key": "expertise_9", "type": "expertise", "level": 9, "count": 2,
         "title": "Level 9: Expertise"},
    ],
    "Cleric": [
        {"key": "divine_order", "type": "cards", "level": 1,
         "title": "Divine Order", "from_feature": "Divine Order",
         "resets": ["cantrips"]},
        {"key": "blessed_strikes", "type": "cards", "level": 7,
         "title": "Level 7: Blessed Strikes",
         "from_feature": "Blessed Strikes"},
    ],
    "Druid": [
        {"key": "primal_order", "type": "cards", "level": 1,
         "title": "Primal Order", "from_feature": "Primal Order",
         "resets": ["cantrips"]},
        {"key": "known_forms", "type": "beasts", "level": 2,
         "title": "Wild Shape: Known Forms"},
        {"key": "land_type", "type": "cards", "level": 3,
         "sub": "Circle of the Land", "tables": True,
         "title": "Circle of the Land: Choose Your Land",
         "subtitle": "Your land decides which spells you always have "
                     "prepared (you can change it after each Long Rest in "
                     "play). Required: tap the one you want.",
         "resets": ["cantrips", "prepared_spells"]},
        {"key": "elemental_fury", "type": "cards", "level": 7,
         "title": "Level 7: Elemental Fury",
         "from_feature": "Elemental Fury"},
    ],
    "Fighter": [
        {"key": "fs1", "type": "fighting_style", "level": 1,
         "title": "Fighting Style"},
        {"key": "weapon_mastery", "type": "weapons", "level": 1,
         "title": "Weapon Mastery",
         "count": {"table": "Weapon Mastery", "default": 3}},
        {"key": "student_of_war", "type": "skill_tool", "level": 3,
         "sub": "Battle Master", "title": "Battle Master: Student of War"},
        {"key": "maneuvers", "type": "options", "level": 3,
         "sub": "Battle Master", "title": "Battle Master: Maneuvers",
         "option_list": "maneuvers",
         "count": {"steps": {3: 3, 7: 5, 10: 7, 15: 9}}},
        {"key": "fs7", "type": "fighting_style", "level": 7,
         "sub": "Champion", "title": "Champion: Additional Fighting Style",
         "different_from": ["fs1"]},
    ],
    "Monk": [
        {"key": "tool_proficiencies", "type": "tools", "level": 1,
         "count": 1, "pool": "artisan_or_instrument",
         "title": "Tool Proficiency"},
    ],
    "Paladin": [
        {"key": "weapon_mastery", "type": "weapons", "level": 1,
         "title": "Weapon Mastery", "count": 2},
        {"key": "fs2", "type": "fighting_style", "level": 2,
         "title": "Level 2: Fighting Style",
         "alternative": ("Blessed Warrior", "Cleric")},
    ],
    "Ranger": [
        {"key": "weapon_mastery", "type": "weapons", "level": 1,
         "title": "Weapon Mastery", "count": 2},
        {"key": "expertise_2", "type": "expertise", "level": 2, "count": 1,
         "title": "Level 2: Deft Explorer (Expertise)"},
        {"key": "languages_2", "type": "languages", "level": 2, "count": 2,
         "title": "Level 2: Deft Explorer (Languages)"},
        {"key": "fs2", "type": "fighting_style", "level": 2,
         "title": "Level 2: Fighting Style",
         "alternative": ("Druidic Warrior", "Druid")},
        {"key": "hunters_prey", "type": "cards", "level": 3,
         "sub": "Hunter", "title": "Hunter's Prey",
         "from_feature": "Hunter’s Prey"},
        {"key": "companion", "type": "cards", "level": 3,
         "sub": "Beast Master", "title": "Primal Companion",
         "options": PRIMAL_COMPANIONS},
        {"key": "otherworldly_glamour", "type": "skills", "level": 3,
         "sub": "Fey Wanderer", "count": 1, "pool": ["Deception",
                                                      "Performance",
                                                      "Persuasion"],
         "title": "Fey Wanderer: Otherworldly Glamour",
         "subtitle": "You gain proficiency in one of these skills."},
        {"key": "defensive_tactics", "type": "cards", "level": 7,
         "sub": "Hunter", "title": "Level 7: Defensive Tactics",
         "from_feature": "Defensive Tactics"},
        {"key": "expertise_9", "type": "expertise", "level": 9, "count": 2,
         "title": "Level 9: Expertise"},
    ],
    "Rogue": [
        {"key": "expertise_1", "type": "expertise", "level": 1, "count": 2,
         "title": "Expertise"},
        {"key": "weapon_mastery", "type": "weapons", "level": 1,
         "title": "Weapon Mastery", "count": 2},
        {"key": "languages_1", "type": "languages", "level": 1, "count": 1,
         "title": "Thieves' Cant: Extra Language"},
        {"key": "expertise_6", "type": "expertise", "level": 6, "count": 2,
         "title": "Level 6: Expertise"},
    ],
    "Sorcerer": [
        {"key": "metamagic", "type": "options", "level": 2,
         "title": "Metamagic", "option_list": "metamagic",
         "count": {"steps": {2: 2, 10: 4, 17: 6}}},
        {"key": "elemental_affinity", "type": "cards", "level": 6,
         "sub": "Draconic Sorcery", "title": "Level 6: Elemental Affinity",
         "options": [(t, [f"You resist {t} damage and add your Charisma "
                          f"modifier to one damage roll of a spell that "
                          f"deals {t} damage."])
                     for t in ELEMENTAL_AFFINITY_TYPES]},
    ],
    "Warlock": [
        {"key": "invocations", "type": "invocations", "level": 1,
         "after_cantrips": True},
        {"key": "arcanum", "type": "arcanum", "level": 11},
    ],
    "Wizard": [
        {"key": "expertise_2", "type": "expertise", "level": 2, "count": 1,
         "title": "Level 2: Scholar",
         "restrict": ["Arcana", "History", "Investigation", "Medicine",
                      "Nature", "Religion"]},
    ],
}

# Mystic Arcanum: Warlock level -> spell level
ARCANUM_LEVELS = {11: 6, 13: 7, 15: 8, 17: 9}

# Invocations that need a follow-up choice of cantrip.
INVOCATION_CANTRIP_CHOICES = {
    "Agonizing Blast": "damage",
    "Eldritch Spear": "damage_range",
    "Repelling Blast": "attack_roll",
}