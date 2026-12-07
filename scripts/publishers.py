"""Game title → publisher mapping for Twitch Index.

Normalize matching via casefold + strip. Categories that aren't games map to
"N/A (category)". Unknown titles return "Unknown".
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Optional

# Non-game Twitch categories / special channels
CATEGORIES: Dict[str, str] = {
    "just chatting": "N/A (category)",
    "irl": "N/A (category)",
    "slots": "N/A (category)",
    "virtual casino": "N/A (category)",
    "sports": "N/A (category)",
    "asmr": "N/A (category)",
    "art": "N/A (category)",
    "djs": "N/A (category)",
    "special events": "N/A (category)",
    "always on": "N/A (category)",
    "zevent": "N/A (category)",
    "retro": "N/A (category)",
    "music": "N/A (category)",
    "pools, hot tubs, and beaches": "N/A (category)",
    "travel & outdoors": "N/A (category)",
    "food & drink": "N/A (category)",
    "talk shows & podcasts": "N/A (category)",
    "science & technology": "N/A (category)",
    "software and game development": "N/A (category)",
    "politics": "N/A (category)",
    "makers & crafting": "N/A (category)",
    "beauty & body art": "N/A (category)",
    "animals, aquariums, and zoos": "N/A (category)",
    "chess": "N/A (category)",
}

# Curated game → publisher (keys must be normalized: casefold + strip)
GAME_PUBLISHERS: Dict[str, str] = {
    # Riot Games
    "league of legends": "Riot Games",
    "valorant": "Riot Games",
    "teamfight tactics": "Riot Games",
    "legends of runeterra": "Riot Games",
    "wild rift": "Riot Games",
    "2xko": "Riot Games",
    # Valve
    "counter-strike": "Valve",
    "counter-strike 2": "Valve",
    "counter-strike: global offensive": "Valve",
    "dota 2": "Valve",
    "deadlock": "Valve",
    "team fortress 2": "Valve",
    "left 4 dead 2": "Valve",
    "half-life": "Valve",
    "half-life 2": "Valve",
    "portal": "Valve",
    "portal 2": "Valve",
    # Epic Games
    "fortnite": "Epic Games",
    "rocket league": "Epic Games",
    "fall guys": "Epic Games",
    # Rockstar / Take-Two
    "grand theft auto v": "Rockstar Games",
    "grand theft auto iv": "Rockstar Games",
    "grand theft auto: san andreas": "Rockstar Games",
    "red dead redemption 2": "Rockstar Games",
    "red dead redemption": "Rockstar Games",
    "gta online": "Rockstar Games",
    # Activision / Blizzard / Microsoft Gaming
    "world of warcraft": "Blizzard Entertainment",
    "overwatch": "Blizzard Entertainment",
    "overwatch 2": "Blizzard Entertainment",
    "hearthstone": "Blizzard Entertainment",
    "diablo iv": "Blizzard Entertainment",
    "diablo 4": "Blizzard Entertainment",
    "diablo iii": "Blizzard Entertainment",
    "starcraft ii": "Blizzard Entertainment",
    "heroes of the storm": "Blizzard Entertainment",
    "call of duty: warzone": "Activision",
    "call of duty: modern warfare iii": "Activision",
    "call of duty: modern warfare ii": "Activision",
    "call of duty: modern warfare 4": "Activision",
    "call of duty: black ops 6": "Activision",
    "call of duty: black ops cold war": "Activision",
    "call of duty": "Activision",
    "minecraft": "Microsoft / Mojang",
    "halo infinite": "Microsoft / 343 Industries",
    "forza horizon 5": "Microsoft / Playground Games",
    "sea of thieves": "Microsoft / Rare",
    # EA
    "ea sports fc 26": "Electronic Arts",
    "ea sports fc 25": "Electronic Arts",
    "ea sports fc 24": "Electronic Arts",
    "fifa 23": "Electronic Arts",
    "apex legends": "Electronic Arts / Respawn",
    "the sims 4": "Electronic Arts",
    "battlefield 2042": "Electronic Arts",
    "battlefield v": "Electronic Arts",
    "star wars jedi: survivor": "Electronic Arts",
    "madden nfl 26": "Electronic Arts",
    "madden nfl 25": "Electronic Arts",
    "nhl 25": "Electronic Arts",
    # Ubisoft
    "rainbow six siege": "Ubisoft",
    "tom clancy's rainbow six siege": "Ubisoft",
    "assassin's creed": "Ubisoft",
    "assassin's creed shadows": "Ubisoft",
    "far cry 6": "Ubisoft",
    "for honor": "Ubisoft",
    "the division 2": "Ubisoft",
    "xdefiant": "Ubisoft",
    # Battlestate
    "escape from tarkov": "Battlestate Games",
    "escape from tarkov: arena": "Battlestate Games",
    # Behaviour
    "dead by daylight": "Behaviour Interactive",
    # NetEase
    "marvel rivals": "NetEase",
    "naraka: bladepoint": "NetEase",
    # Roblox
    "roblox": "Roblox Corporation",
    # Wargaming
    "world of tanks": "Wargaming",
    "world of warships": "Wargaming",
    "world of tanks blitz": "Wargaming",
    # Grinding Gear Games
    "path of exile": "Grinding Gear Games",
    "path of exile 2": "Grinding Gear Games",
    # FromSoftware
    "elden ring": "FromSoftware / Bandai Namco",
    "elden ring nightreign": "FromSoftware / Bandai Namco",
    "dark souls iii": "FromSoftware / Bandai Namco",
    "dark souls": "FromSoftware / Bandai Namco",
    "sekiro: shadows die twice": "FromSoftware / Activision",
    "armored core vi: fires of rubicon": "FromSoftware / Bandai Namco",
    "bloodborne": "FromSoftware / Sony",
    # Capcom
    "street fighter 6": "Capcom",
    "monster hunter wilds": "Capcom",
    "monster hunter: world": "Capcom",
    "resident evil 4": "Capcom",
    "resident evil village": "Capcom",
    "devil may cry 5": "Capcom",
    "onimusha: way of the sword": "Capcom",
    # Take-Two / 2K
    "nba 2k27": "2K / Take-Two",
    "nba 2k26": "2K / Take-Two",
    "nba 2k25": "2K / Take-Two",
    "nba 2k24": "2K / Take-Two",
    "borderlands 3": "2K / Take-Two",
    "borderlands 4": "2K / Take-Two",
    "civilization vi": "2K / Firaxis",
    "civilization vii": "2K / Firaxis",
    # Tencent-related / Krafton / others
    "pubg: battlegrounds": "Krafton / Tencent",
    "pubg": "Krafton / Tencent",
    "league of legends: wild rift": "Riot Games / Tencent",
    # Facepunch / others
    "rust": "Facepunch Studios",
    "project zomboid": "The Indie Stone",
    "black desert": "Pearl Abyss",
    "albion online": "Sandbox Interactive",
    "how to fish": "Unknown",
    "halloween: the game": "Unknown",
    "wardogs": "Team17 / BULKHEAD",
    "mortal shell ii": "Cold Symmetry / Playstack",
    "mortal shell": "Cold Symmetry / Playstack",
    "the blood of dawnwalker": "Rebel Wolves",
    # Nintendo
    "mario kart 8 deluxe": "Nintendo",
    "the legend of zelda: tears of the kingdom": "Nintendo",
    "the legend of zelda: breath of the wild": "Nintendo",
    "super smash bros. ultimate": "Nintendo",
    "pokemon": "Nintendo / The Pokémon Company",
    "animal crossing: new horizons": "Nintendo",
    # Sony
    "god of war ragnarök": "Sony Interactive Entertainment",
    "horizon forbidden west": "Sony Interactive Entertainment",
    "helldivers 2": "Arrowhead / Sony",
    # Other popular
    "genshin impact": "miHoYo / Hoyoverse",
    "honkai: star rail": "miHoYo / Hoyoverse",
    "zenless zone zero": "miHoYo / Hoyoverse",
    "lost ark": "Smilegate / Amazon Games",
    "new world": "Amazon Games",
    "throne and liberty": "NCSoft / Amazon Games",
    "once human": "NetEase",
    "palworld": "Pocketpair",
    "lethal company": "Zeekerss",
    "phasmophobia": "Kinetic Games",
    "among us": "Innersloth",
    "fallout 76": "Bethesda Softworks",
    "the elder scrolls online": "Bethesda Softworks / Zenimax",
    "starfield": "Bethesda Softworks",
    "destiny 2": "Bungie",
    "warframe": "Digital Extremes",
    "osu!": "ppy",
    "geometry dash": "RobTop Games",
    "terraria": "Re-Logic",
    "stagarde valley": "ConcernedApe",
    "stardew valley": "ConcernedApe",
    "balatro": "LocalThunk / Playstack",
    "slay the spire": "Mega Crit",
    "slay the spire 2": "Mega Crit",
    "hunt: showdown": "Crytek",
    "dayz": "Bohemia Interactive",
    "arma 3": "Bohemia Interactive",
    "arma reforger": "Bohemia Interactive",
    "euro truck simulator 2": "SCS Software",
    "american truck simulator": "SCS Software",
    "vrchat": "VRChat Inc.",
    "garry's mod": "Facepunch Studios",
    "unturned": "Smartly Dressed Games",
    "smite": "Hi-Rez Studios",
    "smite 2": "Hi-Rez Studios",
    "paladins": "Hi-Rez Studios",
    "brawlhalla": "Ubisoft / Blue Mammoth",
    "tekken 8": "Bandai Namco",
    "guilty gear strive": "Arc System Works",
    "final fantasy xiv": "Square Enix",
    "final fantasy xiv online": "Square Enix",
    "final fantasy xvi": "Square Enix",
    "dragon quest": "Square Enix",
    "nieR:automata": "Square Enix",
    "maplestory": "Nexon",
    "the first descendant": "Nexon",
    "blue archive": "Nexon / Yostar",
    "ark: survival ascended": "Studio Wildcard",
    "ark: survival evolved": "Studio Wildcard",
    "satisfactory": "Coffee Stain Studios",
    "valheim": "Iron Gate / Coffee Stain",
    "deep rock galactic": "Ghost Ship Games / Coffee Stain",
    "no man's sky": "Hello Games",
    "cyberpunk 2077": "CD Projekt Red",
    "the witcher 3: wild hunt": "CD Projekt Red",
    "baldur's gate 3": "Larian Studios",
    "diablo ii: resurrected": "Blizzard Entertainment",
    "warcraft iii": "Blizzard Entertainment",
    "clash royale": "Supercell",
    "clash of clans": "Supercell",
    "brawl stars": "Supercell",
    "mobile legends: bang bang": "Moonton / ByteDance",
    "arena of valor": "Tencent",
    "honor of kings": "Tencent",
    "delta force": "TiMi Studio / Tencent",
    "once human": "NetEase",
    "fragpunk": "NetEase",
}

# Alias / alternate spellings → canonical key in GAME_PUBLISHERS or CATEGORIES
ALIASES: Dict[str, str] = {
    "cs2": "counter-strike",
    "cs:go": "counter-strike",
    "csgo": "counter-strike",
    "gta v": "grand theft auto v",
    "gta 5": "grand theft auto v",
    "gta5": "grand theft auto v",
    "wow": "world of warcraft",
    "lol": "league of legends",
    "ow2": "overwatch",
    "ow": "overwatch",
    "dbd": "dead by daylight",
    "eft": "escape from tarkov",
    "tarkov": "escape from tarkov",
    "poe": "path of exile",
    "poe2": "path of exile 2",
    "r6": "rainbow six siege",
    "r6 siege": "rainbow six siege",
    "cod warzone": "call of duty: warzone",
    "warzone": "call of duty: warzone",
    "fc 26": "ea sports fc 26",
    "fc26": "ea sports fc 26",
    "fifa": "ea sports fc 26",
    "tft": "teamfight tactics",
    "pubg battlegrounds": "pubg: battlegrounds",
    "playerunknown's battlegrounds": "pubg: battlegrounds",
}


def normalize(name: str) -> str:
    """Normalize a game title for lookup."""
    if not name:
        return ""
    s = name.casefold().strip()
    s = re.sub(r"\s+", " ", s)
    return s


def lookup_publisher(game: str) -> str:
    """Return publisher for a game title, or Unknown / N/A (category)."""
    key = normalize(game)
    if not key:
        return "Unknown"

    # Direct category
    if key in CATEGORIES:
        return CATEGORIES[key]

    # Alias → resolve then lookup
    if key in ALIASES:
        key = ALIASES[key]
        if key in CATEGORIES:
            return CATEGORIES[key]

    if key in GAME_PUBLISHERS:
        return GAME_PUBLISHERS[key]

    # Fuzzy: strip trademark punctuation / common suffixes
    soft = key.replace("™", "").replace("®", "").strip()
    if soft in GAME_PUBLISHERS:
        return GAME_PUBLISHERS[soft]
    if soft in CATEGORIES:
        return CATEGORIES[soft]

    return "Unknown"


def build_publishers_export() -> dict:
    """Build a JSON-serializable dict of all known mappings (for data/publishers.json)."""
    out = {}
    for k, v in sorted(CATEGORIES.items()):
        out[k] = v
    for k, v in sorted(GAME_PUBLISHERS.items()):
        out[k] = v
    return out


def save_publishers_json(path: Optional[Path] = None) -> Path:
    """Write curated map to data/publishers.json."""
    if path is None:
        path = Path(__file__).resolve().parent.parent / "data" / "publishers.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "categories": CATEGORIES,
        "games": GAME_PUBLISHERS,
        "aliases": ALIASES,
        "notes": "Keys are casefold-normalized. lookup_publisher() also applies aliases.",
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    p = save_publishers_json()
    print(f"Wrote {p}")
    for sample in [
        "Just Chatting",
        "League of Legends",
        "VALORANT",
        "Escape from Tarkov",
        "Some Obscure Indie",
        "GTA V",
    ]:
        print(f"  {sample!r} → {lookup_publisher(sample)}")
