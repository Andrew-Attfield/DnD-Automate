"""Character inventory: items grouped by category, with a recently-removed list.

Record fields:
  inventory     [{"name", "qty", "category"}]
  removed_items [{"name", "qty", "category"}]  (newest first)
Characters made before this existed are migrated from their starting
equipment the first time they are opened.
"""
import re

from character_sheet import ARMOR
from class_rules import WEAPONS
import equipment_data

CATEGORIES = ["Weapons", "Armour", "Currency", "Tools", "Magic Items",
              "Consumables", "Adventuring Gear", "Other"]
REMOVED_LIMIT = 30

_TOOL_WORDS = ("supplies", "tools", "kit", "instrument", "lute", "flute",
               "drum", "lyre", "horn", "viol", "pipes", "shawm", "dulcimer",
               "bagpipes", "set", "thieves", "disguise", "forgery",
               "herbalism", "navigator", "poisoner", "dice", "cards")
_CONSUMABLE_WORDS = ("potion", "scroll", "rations", "holy water", "oil",
                     "arrows", "bolts", "bullets", "needles", "acid",
                     "antitoxin", "torch", "parchment", "ink", "paper",
                     "healer's kit")
_ARMOUR_EXTRA = ("shield",)
_CURRENCY = ("gp", "sp", "cp", "ep", "pp")


def categorise(name):
    known = equipment_data.kind(name)
    if known == "weapon":
        return "Weapons"
    if known in ("armor", "shield"):
        return "Armour"
    low = name.lower().strip()
    if low in _CURRENCY or low.endswith(" gold") or low in ("gold", "coins"):
        return "Currency"
    if low == "shield" or any(low == a.lower() for a in ARMOR):
        return "Armour"
    for weapon in WEAPONS:
        if re.search(r"(?<![A-Za-z])" + re.escape(weapon.lower()) + r"s?(?![A-Za-z])", low):
            return "Weapons"
    if any(w in low for w in _CONSUMABLE_WORDS):
        return "Consumables"
    if any(re.search(r"\b" + w + r"\b", low) for w in _TOOL_WORDS):
        return "Tools"
    if "+1" in low or "+2" in low or "+3" in low or "wand" in low or "ring of" in low:
        return "Magic Items"
    return "Adventuring Gear"


def _split(text):
    return [p.strip() for p in re.split(r"[,\n]", str(text or "")) if p.strip()]


def parse_item(text):
    """'20 Arrows' -> ('Arrows', 20); 'Mace' -> ('Mace', 1)."""
    m = re.match(r"^(\d+)\s+(?!days?\b)(.+)$", text.strip())
    if m:
        return m.group(2).strip(), int(m.group(1))
    return text.strip(), 1


def add_item(record, name, qty=1, category=None):
    """Add to the inventory, merging with an item of the same name."""
    name = name.strip()
    if not name or qty < 1:
        return None
    name = equipment_data.canonical(name) or name  # 'plate armour' -> 'Plate Armor'
    inv = record.setdefault("inventory", [])
    for item in inv:
        if item["name"].lower() == name.lower():
            item["qty"] += qty
            return item
    item = {"name": name, "qty": qty, "equipped": False,
            "category": category if category in CATEGORIES else categorise(name)}
    inv.append(item)
    return item


EQUIPABLE = ("Weapons", "Armour")


def equipable(item):
    return item.get("category") in EQUIPABLE


def _is_body_armour(name):
    return equipment_data.kind(name) == "armor"


def _migrate_equipped(record):
    """Old inventories had no equipped flag: wear what was being used."""
    changed = False
    inv = record.get("inventory", [])
    for item in inv:
        if "equipped" in item:
            continue
        changed = True
        item["equipped"] = False
        if item["category"] == "Weapons":
            item["equipped"] = True
        elif item["category"] == "Armour":
            if item["name"] == "Shield":
                item["equipped"] = not any(
                    i.get("equipped") and i["name"] == "Shield" for i in inv)
            elif equipment_data.kind(item["name"]) == "shield":
                item["equipped"] = not any(
                    i.get("equipped") and equipment_data.kind(i["name"]) == "shield"
                    for i in inv)
            elif _is_body_armour(item["name"]):
                item["equipped"] = not any(
                    i.get("equipped") and _is_body_armour(i["name"])
                    for i in inv)
    return changed


def equip(record, name):
    """Equip a weapon or armour. Only one body armour and one shield."""
    inv = record.get("inventory", [])
    target = next((i for i in inv if i["name"] == name), None)
    if not target or not equipable(target):
        return None
    if _is_body_armour(name):
        for i in inv:
            if i is not target and _is_body_armour(i["name"]):
                i["equipped"] = False
    if equipment_data.kind(name) == "shield":
        for i in inv:
            if i is not target and equipment_data.kind(i["name"]) == "shield":
                i["equipped"] = False
    target["equipped"] = True
    return target


def unequip(record, name):
    for i in record.get("inventory", []):
        if i["name"] == name:
            i["equipped"] = False
            return i
    return None


def equipped_items(record):
    return sorted((i for i in record.get("inventory", [])
                   if equipable(i) and i.get("equipped")),
                  key=lambda i: (i["category"] != "Weapons", i["name"].lower()))


def ensure_inventory(record):
    """Create the inventory from starting equipment if it does not exist.
    Returns True when the record changed and should be saved."""
    if isinstance(record.get("inventory"), list):
        record.setdefault("removed_items", [])
        return _migrate_equipped(record)
    record["inventory"] = []
    record["removed_items"] = []
    gold = 0
    for key in ("class_equipment", "background_equipment"):
        entry = record.get(key) or {}
        packs = entry.get("packs") or {}
        for part in _split(entry.get("items")):
            name, qty = parse_item(part)
            if name in packs:
                for sub in _split(packs[name]):
                    sname, sqty = parse_item(sub)
                    if re.match(r"^\d+ days of ", sub):
                        sname, sqty = sub.split(" of ", 1)[1], int(sub.split()[0])
                        sname = sname.strip()
                    add_item(record, sname, sqty)
            else:
                add_item(record, name, qty)
        gold += int(entry.get("gold") or 0)
    if not gold:
        gold = 0
    if gold or record.get("starting_gold"):
        add_item(record, "GP", gold or int(record.get("starting_gold", 0)),
                 "Currency")
    for item in record["inventory"]:
        item.pop("equipped", None)
    _migrate_equipped(record)  # starting gear counts as equipped
    return True


def remove_item(record, name):
    inv = record.get("inventory", [])
    for i, item in enumerate(inv):
        if item["name"] == name:
            gone = inv.pop(i)
            rem = record.setdefault("removed_items", [])
            rem.insert(0, dict(gone))
            del rem[REMOVED_LIMIT:]
            return gone
    return None


def restore_item(record, index):
    rem = record.get("removed_items", [])
    if not 0 <= index < len(rem):
        return None
    gone = rem.pop(index)
    return add_item(record, gone["name"], gone["qty"], gone["category"])


def set_quantity(record, name, qty):
    """Set a quantity. 0 or less removes the item (it goes to Recently removed)."""
    for item in record.get("inventory", []):
        if item["name"] == name:
            if qty < 1:
                return remove_item(record, name)
            item["qty"] = qty
            return item
    return None


def grouped(record):
    """[(category, [items])] in category order, skipping empty ones."""
    inv = [i for i in record.get("inventory", [])
           if not (equipable(i) and i.get("equipped"))]
    out = []
    for cat in CATEGORIES:
        items = sorted((i for i in inv if i["category"] == cat),
                       key=lambda i: i["name"].lower())
        if items:
            out.append((cat, items))
    return out


def names(record, categories=None):
    """{name: qty} of inventory items, optionally limited to categories."""
    return {i["name"]: i["qty"] for i in record.get("inventory", [])
            if categories is None or i["category"] in categories}


def gear_text(record):
    """Comma text of armour/weapons for the AC calculation."""
    return ", ".join(i["name"] for i in equipped_items(record))


# First matching keyword wins, so put specific words before general ones.
_ICONS = [
    ("shield", "🛡️"), ("bow", "🏹"), ("crossbow", "🏹"), ("arrow", "🏹"),
    ("bolt", "🏹"), ("dagger", "🗡️"), ("sword", "⚔️"), ("scimitar", "⚔️"),
    ("rapier", "⚔️"), ("axe", "🪓"), ("hammer", "🔨"), ("mace", "🔨"),
    ("club", "🏏"), ("quarterstaff", "🪄"), ("staff", "🪄"), ("wand", "🪄"),
    ("spear", "🔱"), ("trident", "🔱"), ("lance", "🔱"), ("pike", "🔱"),
    ("sickle", "🌙"), ("sling", "🪃"), ("dart", "🎯"), ("javelin", "🔱"),
    ("whip", "➰"), ("flail", "⛓️"), ("glaive", "🔱"), ("halberd", "🪓"),
    ("morningstar", "⭐"), ("pick", "⛏️"), ("blowgun", "🎯"), ("net", "🕸️"),
    ("armor", "🥋"), ("armour", "🥋"), ("mail", "⛓️"), ("breastplate", "🥋"),
    ("chain shirt", "⛓️"), ("plate", "🥋"), ("gp", "🪙"), ("sp", "🪙"),
    ("cp", "🪙"), ("ep", "🪙"), ("pp", "🪙"), ("gold", "🪙"), ("coin", "🪙"),
    ("rope", "🪢"), ("potion", "🧪"), ("holy water", "💧"), ("water", "💧"),
    ("antitoxin", "🧪"), ("acid", "🧪"), ("oil", "🛢️"), ("scroll", "📜"),
    ("parchment", "📜"), ("paper", "📜"), ("map", "🗺️"), ("book", "📖"),
    ("journal", "📖"), ("ink", "🖋️"), ("pen", "🖋️"), ("holy symbol", "✝️"),
    ("symbol", "✝️"), ("focus", "🔮"), ("orb", "🔮"), ("crystal", "🔮"),
    ("lamp", "🪔"), ("lantern", "🏮"), ("torch", "🔦"), ("candle", "🕯️"),
    ("tinderbox", "🔥"), ("rations", "🍖"), ("waterskin", "🧴"),
    ("backpack", "🎒"), ("pack", "🎒"), ("pouch", "👝"), ("sack", "👜"),
    ("bag", "👜"), ("chest", "🧰"), ("blanket", "🛏️"), ("bedroll", "🛏️"),
    ("tent", "⛺"), ("robe", "👘"), ("clothes", "👕"), ("costume", "🎭"),
    ("hat", "🎩"), ("boots", "🥾"), ("cloak", "🧥"), ("mantle", "🧥"),
    ("ring", "💍"), ("amulet", "📿"), ("necklace", "📿"), ("lute", "🎶"),
    ("flute", "🎶"), ("drum", "🥁"), ("lyre", "🎶"), ("horn", "📯"),
    ("viol", "🎻"), ("pipes", "🎶"), ("instrument", "🎶"), ("thieves", "🗝️"),
    ("lockpick", "🗝️"), ("key", "🗝️"), ("herbalism", "🌿"), ("herb", "🌿"),
    ("healer", "🩹"), ("bandage", "🩹"), ("alchemist", "⚗️"),
    ("brewer", "🍺"), ("calligrapher", "🖋️"), ("carpenter", "🪚"),
    ("cartographer", "🗺️"), ("cobbler", "🥾"), ("cook", "🍳"),
    ("glassblower", "🫙"), ("jeweler", "💎"), ("leatherworker", "🧵"),
    ("mason", "🧱"), ("painter", "🎨"), ("potter", "🏺"), ("smith", "⚒️"),
    ("tinker", "🔧"), ("weaver", "🧵"), ("woodcarver", "🪵"),
    ("navigator", "🧭"), ("compass", "🧭"), ("disguise", "🎭"),
    ("forgery", "🖋️"), ("poisoner", "☠️"), ("poison", "☠️"),
    ("dice", "🎲"), ("cards", "🃏"), ("chess", "♟️"), ("mirror", "🪞"),
    ("telescope", "🔭"), ("spyglass", "🔭"), ("shovel", "🪏"),
    ("crowbar", "🔧"), ("chain", "⛓️"), ("bell", "🔔"), ("whistle", "📯"),
    ("hammock", "🛏️"), ("vial", "🧪"), ("flask", "🧪"), ("jug", "🏺"),
    ("tankard", "🍺"), ("ladder", "🪜"), ("fishing", "🎣"), ("trap", "🪤"),
    ("manacles", "⛓️"), ("pole", "📏"), ("tools", "🛠️"), ("supplies", "🛠️"),
    ("kit", "🧰"), ("set", "🛠️"),
]
_CATEGORY_ICON = {"Weapons": "⚔️", "Armour": "🥋", "Currency": "🪙",
                  "Tools": "🛠️", "Magic Items": "✨", "Consumables": "🧪",
                  "Adventuring Gear": "🎒", "Other": "📦"}


def icon_for(name, category=None):
    low = name.lower()
    words = re.findall(r"[a-z']+", low)
    for key, icon in _ICONS:
        if " " in key:
            if key in low:
                return icon
        elif key in words or key + "s" in words or (
                (len(key) > 3 or key in ("bow", "axe")) and key in low):
            return icon
    return _CATEGORY_ICON.get(category, "📦")


def category_icon(category):
    return _CATEGORY_ICON.get(category, "📦")