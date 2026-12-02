
"""
Buffs, debuffs and conditions (no user-interface code).
 
Each effect has a plain-language description and the changes it makes to the
character: Armor Class, Speed, advantage or disadvantage, bonus dice and so
on.  `apply_effects` adds them all up for a character so the combat screens
can show the result.
 
CHECK AGAINST YOUR HANDBOOK (written from memory, the rules glossary was not
supplied): every entry in CATALOG below.
 
Keys in an entry:
    kind      "buff" or "debuff"
    desc      what it does, in plain words
    ac        change to Armor Class
    speed0    True if your Speed becomes 0
    speed_x   multiplier for Speed (Haste doubles it)
    attack    "adv" / "dis": your attack rolls
    attack_die, save_die, check_die   e.g. "+1d4" / "-1d4"
    check     "adv" / "dis": your ability checks
    save      "adv" / "dis": all your saving throws
    save_adv / save_dis   [ability abbreviations] for specific saves
    auto_fail [ability abbreviations] saves you automatically fail
    attackers "adv" / "dis": attack rolls made against you
    incap     True: can't take actions, Bonus Actions or Reactions
    resist    [damage types] you resist
    notes     extra lines that can't be turned into a number
"""
 
PHYSICAL = ["Bludgeoning", "Piercing", "Slashing"]
 
CATALOG = {
    # ----- conditions -----
    "Blinded": {"kind": "debuff", "attack": "dis", "attackers": "adv",
                "desc": "You can't see. You automatically fail any check "
                        "that needs sight. Attack rolls against you have "
                        "Advantage, and your attack rolls have Disadvantage."},
    "Charmed": {"kind": "debuff",
                "desc": "You can't attack the creature that charmed you or "
                        "target it with harmful effects. It has Advantage on "
                        "any social check against you."},
    "Deafened": {"kind": "debuff",
                 "desc": "You can't hear. You automatically fail any check "
                         "that needs hearing."},
    "Frightened": {"kind": "debuff", "attack": "dis", "check": "dis",
                   "desc": "While you can see what frightens you, you have "
                           "Disadvantage on ability checks and attack rolls, "
                           "and you can't willingly move closer to it."},
    "Grappled": {"kind": "debuff", "speed0": True,
                 "notes": ["Disadvantage on attack rolls against anyone "
                           "except the creature grappling you."],
                 "desc": "Your Speed is 0 and can't increase. You have "
                         "Disadvantage on attack rolls against anyone other "
                         "than the grappler. You can escape with an "
                         "Athletics or Acrobatics check."},
    "Incapacitated": {"kind": "debuff", "incap": True,
                      "desc": "You can't take any actions, Bonus Actions or "
                              "Reactions. Your concentration is broken, you "
                              "can't speak, and you have Disadvantage on "
                              "Initiative rolls."},
    "Invisible": {"kind": "buff", "attack": "adv", "attackers": "dis",
                  "desc": "You can't be seen without special senses. Attack "
                          "rolls against you have Disadvantage and your "
                          "attack rolls have Advantage. You have Advantage "
                          "on Initiative rolls."},
    "Paralyzed": {"kind": "debuff", "incap": True, "speed0": True,
                  "auto_fail": ["STR", "DEX"], "attackers": "adv",
                  "notes": ["Any hit from within 5 feet is a Critical Hit."],
                  "desc": "You are Incapacitated and can't move or speak. "
                          "You automatically fail Strength and Dexterity "
                          "saving throws. Attack rolls against you have "
                          "Advantage, and any hit from within 5 feet is a "
                          "Critical Hit."},
    "Petrified": {"kind": "debuff", "incap": True, "speed0": True,
                  "auto_fail": ["STR", "DEX"], "attackers": "adv",
                  "resist": ["all damage"],
                  "desc": "You are turned to stone: Incapacitated, can't "
                          "move or speak, and unaware of the world. Attack "
                          "rolls against you have Advantage. You automatically "
                          "fail Strength and Dexterity saves, resist all "
                          "damage and are immune to Poison."},
    "Poisoned": {"kind": "debuff", "attack": "dis", "check": "dis",
                 "desc": "You have Disadvantage on attack rolls and ability "
                         "checks."},
    "Prone": {"kind": "debuff", "attack": "dis",
              "notes": ["Attack rolls against you have Advantage if the "
                        "attacker is within 5 feet, otherwise Disadvantage.",
                        "Your only movement options are crawling or standing "
                        "up (which costs half your Speed)."],
              "desc": "You lie on the ground. You have Disadvantage on "
                      "attack rolls. Attacks against you have Advantage if "
                      "the attacker is within 5 feet, and Disadvantage "
                      "otherwise. You can only crawl, or stand up by "
                      "spending half your Speed."},
    "Restrained": {"kind": "debuff", "speed0": True, "attack": "dis",
                   "attackers": "adv", "save_dis": ["DEX"],
                   "desc": "Your Speed is 0. Attack rolls against you have "
                           "Advantage, and your attack rolls and Dexterity "
                           "saving throws have Disadvantage."},
    "Stunned": {"kind": "debuff", "incap": True, "auto_fail": ["STR", "DEX"],
                "attackers": "adv",
                "desc": "You are Incapacitated and can speak only falteringly. "
                        "You automatically fail Strength and Dexterity saves. "
                        "Attack rolls against you have Advantage."},
    "Unconscious": {"kind": "debuff", "incap": True, "speed0": True,
                    "auto_fail": ["STR", "DEX"], "attackers": "adv",
                    "notes": ["You are also Prone. Any hit from within 5 "
                              "feet is a Critical Hit."],
                    "desc": "You are Incapacitated, Prone, can't move or "
                            "speak and are unaware of your surroundings. You "
                            "drop what you're holding. You automatically fail "
                            "Strength and Dexterity saves. Attack rolls "
                            "against you have Advantage, and hits from within "
                            "5 feet are Critical Hits."},
    "Exhaustion": {"kind": "debuff",
                   "desc": "Each level of Exhaustion gives you -2 on every "
                           "d20 roll (attacks, checks and saves) and lowers "
                           "your Speed by 5 feet. At level 6 you die. A Long "
                           "Rest removes one level."},
    # ----- spells and abilities -----
    "Bless": {"kind": "buff", "attack_die": "+1d4", "save_die": "+1d4",
              "desc": "Add 1d4 to your attack rolls and saving throws while "
                      "the spell lasts (concentration, up to 1 minute)."},
    "Bane": {"kind": "debuff", "attack_die": "-1d4", "save_die": "-1d4",
             "desc": "Subtract 1d4 from your attack rolls and saving throws "
                     "while the spell lasts."},
    "Shield of Faith": {"kind": "buff", "ac": 2,
                        "desc": "+2 to your Armor Class while the spell "
                                "lasts (concentration, up to 10 minutes)."},
    "Shield": {"kind": "buff", "ac": 5,
               "desc": "+5 to your Armor Class until the start of your next "
                       "turn, including against the triggering attack. You "
                       "take no damage from Magic Missile."},
    "Haste": {"kind": "buff", "ac": 2, "speed_x": 2, "save_adv": ["DEX"],
              "notes": ["You get one extra action each turn (Attack with one "
                        "weapon attack only, Dash, Disengage, Hide or Utilize)."
                        " When it ends you can't move or act for a turn."],
              "desc": "Your Speed is doubled, you gain +2 AC and Advantage on "
                      "Dexterity saving throws, and you get an extra action "
                      "each turn (limited). When the spell ends you can't "
                      "move or take actions until after your next turn."},
    "Mage Armor": {"kind": "buff", "mage_armor": True,
                   "desc": "If you're not wearing armor, your Armor Class "
                           "becomes 13 + your Dexterity modifier for 8 hours."},
    "Guidance": {"kind": "buff", "check_die": "+1d4",
                 "desc": "Once before the spell ends, add 1d4 to one ability "
                         "check of your choice (concentration, up to 1 "
                         "minute)."},
    "Resistance": {"kind": "buff", "save_die": "+1d4",
                   "desc": "Once before the spell ends, add 1d4 to one saving "
                           "throw, or resist one damage type (concentration)."},
    "Heroism": {"kind": "buff",
                "notes": ["You are immune to the Frightened condition.",
                          "At the start of each of your turns you gain "
                          "Temporary Hit Points equal to your spellcasting "
                          "modifier."],
                "desc": "You can't be Frightened, and at the start of each of "
                        "your turns you gain Temporary Hit Points equal to "
                        "the caster's spellcasting modifier."},
    "Rage": {"kind": "buff", "resist": PHYSICAL,
             "notes": ["Strength checks and Strength saving throws have "
                       "Advantage.",
                       "You can't cast spells or concentrate while raging."],
             "desc": "You resist Bludgeoning, Piercing and Slashing damage, "
                     "add bonus damage to Strength-based attacks, and have "
                     "Advantage on Strength checks and saves. You can't "
                     "cast spells or concentrate."},
    "Bardic Inspiration": {"kind": "buff",
                           "notes": ["Add the die to one d20 roll (attack, "
                                     "check or save) after you see the roll, "
                                     "then it is used up."],
                           "desc": "A bard gave you an inspiration die. "
                                   "Once, add it to one d20 roll after seeing "
                                   "the result."},
    "Heroic Inspiration": {"kind": "buff",
                           "notes": ["Reroll any one die and use the new "
                                     "roll."],
                           "desc": "Once, you can reroll any die and use the "
                                   "new result."},
    "Dodging": {"kind": "buff", "attackers": "dis", "save_adv": ["DEX"],
                "desc": "You took the Dodge action: until the start of your "
                        "next turn, attack rolls against you have "
                        "Disadvantage (if you can see the attacker) and you "
                        "have Advantage on Dexterity saving throws."},
    "Half Cover": {"kind": "buff", "ac": 2, "save_adv": [],
                   "save_die": "", "dex_save": 2,
                   "desc": "Something blocks half your body: +2 to Armor "
                           "Class and Dexterity saving throws against attacks "
                           "and effects from the other side."},
    "Three-Quarters Cover": {"kind": "buff", "ac": 5, "dex_save": 5,
                             "desc": "Most of your body is blocked: +5 to "
                                     "Armor Class and Dexterity saving "
                                     "throws against attacks and effects "
                                     "from the other side."},
    "Temporary Hit Points": {"kind": "buff",
                             "desc": "Extra hit points that absorb damage "
                                     "first. Track them with the Temp HP "
                                     "button on the Hit Points card."},
}
 
BUFFS = [n for n, e in CATALOG.items() if e["kind"] == "buff"]
DEBUFFS = [n for n, e in CATALOG.items() if e["kind"] == "debuff"]
 
CUSTOM_TEXT = ("A custom effect. The app can't change your numbers for it, "
               "so apply it yourself.")
 
 
def describe(effect):
    """Plain-language description of one active effect (a dict with name,
    kind and maybe level)."""
    if effect.get("desc"):
        return effect["desc"]
    entry = CATALOG.get(effect["name"])
    if not entry:
        return CUSTOM_TEXT
    text = entry["desc"]
    if effect["name"] == "Exhaustion":
        level = effect.get("level", 1)
        text += (f" You're at level {level}: -{2 * level} to d20 rolls and "
                 f"-{5 * level} ft. of Speed.")
    return text
 
 
def label(effect):
    if effect["name"] == "Exhaustion":
        return f"Exhaustion (level {effect.get('level', 1)})"
    return effect["name"]
 
 
def _combine(values):
    """Advantage and Disadvantage cancel each other out."""
    adv, dis = "adv" in values, "dis" in values
    if adv and dis:
        return "cancel"
    return "adv" if adv else "dis" if dis else None
 
 
def apply_effects(record, sheet):
    """What the active effects add up to.
 
    Returns a dict:
        ac, ac_delta, speed, speed_delta, incap,
        attack (None/"adv"/"dis"/"cancel"), check, attackers,
        attack_dice, check_dice, save_dice   (lists like ["+1d4 (Bless)"]),
        exhaustion (levels), saves {abbr: None/"adv"/"dis"/"cancel"/"fail"},
        dex_save (flat bonus), resist [types], notes [(source, text)],
        sources {key: [effect names]}    which effects cause each change
        lines [(heading, text)]          a ready-made summary
    """
    effects = record.get("effects", [])
    out = {"ac": sheet["ac"], "ac_delta": 0, "speed": sheet["speed"],
           "speed_delta": 0, "incap": False, "attack": None, "check": None,
           "attackers": None, "attack_dice": [], "check_dice": [],
           "save_dice": [], "exhaustion": 0, "saves": {}, "dex_save": 0,
           "resist": [], "notes": [], "sources": {}, "lines": []}
    attack, check, attackers = [], [], []
    saves = {a: [] for a in ("STR", "DEX", "CON", "INT", "WIS", "CHA")}
    all_saves = []
    speed0 = False
    mult = 1
    src = out["sources"]
 
    def note_src(key, name):
        src.setdefault(key, []).append(name)
 
    for effect in effects:
        name = effect["name"]
        entry = dict(CATALOG.get(name) or {})
        entry.update(effect.get("entry") or {})
        if not entry:
            continue
        shown = label(effect)
        if entry.get("ac"):
            out["ac_delta"] += entry["ac"]
            note_src("ac", shown)
        if entry.get("mage_armor") and sheet.get("ac_note") == "no armor":
            dex = sheet["initiative"]
            if 13 + dex > out["ac"]:
                out["ac_delta"] += 13 + dex - sheet["ac"]
                note_src("ac", shown)
        if entry.get("speed0"):
            speed0 = True
            note_src("speed", shown)
        if entry.get("speed_x"):
            mult *= entry["speed_x"]
            note_src("speed", shown)
        if entry.get("incap"):
            out["incap"] = True
            note_src("incap", shown)
        for key, bucket in (("attack", attack), ("check", check),
                            ("attackers", attackers)):
            if entry.get(key):
                bucket.append(entry[key])
                note_src(key, shown)
        for key, bucket in (("attack_die", out["attack_dice"]),
                            ("check_die", out["check_dice"]),
                            ("save_die", out["save_dice"])):
            if entry.get(key):
                bucket.append(f"{entry[key]} ({shown})")
        if entry.get("save"):
            all_saves.append(entry["save"])
        for ab in entry.get("save_adv", []):
            saves[ab].append("adv")
            note_src("save_" + ab, shown)
        for ab in entry.get("save_dis", []):
            saves[ab].append("dis")
            note_src("save_" + ab, shown)
        for ab in entry.get("auto_fail", []):
            saves[ab].append("fail")
            note_src("save_" + ab, shown)
        if entry.get("dex_save"):
            out["dex_save"] += entry["dex_save"]
        for kind in entry.get("resist", []):
            if kind not in out["resist"]:
                out["resist"].append(kind)
            note_src("resist", shown)
        for text in entry.get("notes", []):
            out["notes"].append((shown, text))
        if name == "Exhaustion":
            level = effect.get("level", 1)
            out["exhaustion"] = level
            out["ac_delta"] += 0
            note_src("exhaustion", shown)
        if name.startswith("Rage") and record.get("class") == "Barbarian":
            from class_engine import class_row
            bonus = class_row("Barbarian", record.get("level", 1)).get(
                "Rage Damage")
            if bonus:
                out["notes"].append((shown, f"Add +{bonus} damage to attacks "
                                     "that use Strength."))
 
    out["ac"] = sheet["ac"] + out["ac_delta"]
    out["speed"] = 0 if speed0 else max(
        0, int(sheet["speed"] * mult) - 5 * out["exhaustion"])
    out["speed_delta"] = out["speed"] - sheet["speed"]
    out["attack"] = _combine(attack)
    out["check"] = _combine(check)
    out["attackers"] = _combine(attackers)
    for ab, values in saves.items():
        if "fail" in values:
            out["saves"][ab] = "fail"
        else:
            out["saves"][ab] = _combine(values + all_saves)
 
    lines = out["lines"]
 
    def who(key):
        return ", ".join(dict.fromkeys(src.get(key, [])))
 
    words = {"adv": "Advantage", "dis": "Disadvantage",
             "cancel": "Advantage and Disadvantage cancel out (roll "
                       "normally)"}
    if out["incap"]:
        lines.append(("Actions", f"You can't take actions, Bonus Actions or "
                      f"Reactions ({who('incap')})."))
    if out["ac_delta"]:
        lines.append(("Armor Class", f"{out['ac_delta']:+d} "
                      f"({who('ac')}), now {out['ac']}."))
    if speed0 or out["speed_delta"]:
        names = ", ".join(dict.fromkeys(src.get("speed", [])
                                        + src.get("exhaustion", [])))
        lines.append(("Speed", f"{out['speed']} ft. ({names})."))
    if out["attack"]:
        lines.append(("Your attack rolls", f"{words[out['attack']]} "
                      f"({who('attack')})."))
    if out["attack_dice"]:
        lines.append(("Your attack rolls", "also " + ", ".join(
            out["attack_dice"]) + "."))
    if out["check"]:
        lines.append(("Your ability checks", f"{words[out['check']]} "
                      f"({who('check')})."))
    if out["check_dice"]:
        lines.append(("Your ability checks", ", ".join(out["check_dice"])
                      + " (once)."))
    if out["attackers"]:
        lines.append(("Attacks against you", f"{words[out['attackers']]} "
                      f"({who('attackers')})."))
    if out["save_dice"]:
        lines.append(("Your saving throws", ", ".join(out["save_dice"]) + "."))
    if out["exhaustion"]:
        lines.append(("All d20 rolls", f"-{2 * out['exhaustion']} "
                      f"({who('exhaustion')})."))
    if out["dex_save"]:
        lines.append(("Dexterity saves against effects from the other side "
                      "of cover", f"+{out['dex_save']}."))
    for ab, state in out["saves"].items():
        if state:
            text = ("automatically fail" if state == "fail" else
                    words[state])
            lines.append((f"{ab} saving throws", f"{text} ({who('save_' + ab)}"
                          ")."))
    if out["resist"]:
        lines.append(("Damage resistance", ", ".join(out["resist"]) + " ("
                      + who("resist") + ")."))
    for source, text in out["notes"]:
        lines.append((source, text))
    return out
 