"""Build game -> owner -> listed ticker map for every game in the snapshots."""
import json, glob, os, re, csv
from collections import defaultdict
ROOT='/workspace/twitch_index'
def norm(s): return re.sub(r'\s+',' ',s.casefold().strip())

# ticker -> (listed parent name, exchange, local benchmark)
TICKERS = {
 'MSFT':('Microsoft','NASDAQ','SPY'), 'TTWO':('Take-Two Interactive','NASDAQ','SPY'),
 '0700.HK':('Tencent Holdings','HKEX','^HSI'), 'UBI.PA':('Ubisoft Entertainment','Euronext Paris','^FCHI'),
 'NTES':('NetEase (ADR)','NASDAQ','SPY'), '036570.KS':('NCSoft (NC)','KRX','^KS11'),
 '9766.T':('Konami Group','TSE','^N225'), '9697.T':('Capcom','TSE','^N225'),
 '259960.KS':('Krafton','KRX','^KS11'), 'RBLX':('Roblox','NYSE','SPY'), '7974.T':('Nintendo','TSE','^N225'),
 '6758.T':('Sony Group','TSE','^N225'), '9684.T':('Square Enix Holdings','TSE','^N225'),
 '6460.T':('Sega Sammy Holdings','TSE','^N225'), '7832.T':('Bandai Namco Holdings','TSE','^N225'),
 '9468.T':('Kadokawa','TSE','^N225'), 'EVPL.L':('Everplay Group (ex-Team17)','LSE AIM','^FTSE'),
 'CDR.WA':('CD Projekt','WSE','ETFBW20TR.WA'), 'PDX.ST':('Paradox Interactive','Nasdaq Stockholm','^OMX'),
 '3659.T':('Nexon','TSE','^N225'), 'REMEDY.HE':('Remedy Entertainment','Nasdaq Helsinki','^OMXH25'),
 'COFFEE-B.ST':('Coffee Stain Group','Nasdaq First North Stockholm','^OMX'), 'TBLD.L':('tinyBuild','LSE AIM','^FTSE'),
 '263750.KQ':('Pearl Abyss','KOSDAQ','^KQ11'), 'SF.ST':('Stillfront Group','Nasdaq Stockholm','^OMX'),
 '251270.KS':('Netmarble','KRX','^KS11'), 'EG7.ST':('Enad Global 7','Nasdaq Stockholm','^OMX'),
 '069080.KQ':('Webzen','KOSDAQ','^KQ11'), 'HAS':('Hasbro','NASDAQ','SPY'),
 'STAR-B.ST':('Starbreeze','Nasdaq Stockholm','^OMX'), 'DIB.MI':('Digital Bros (505 Games)','Euronext Milan','FTSEMIB.MI'),
 'SNAL':('Snail Inc.','NASDAQ','SPY'), 'ALPUL.PA':('Pullup Entertainment (ex-Focus)','Euronext Growth Paris','^FCHI'),
 '002624.SZ':('Perfect World','SZSE','399001.SZ'),
}
L=lambda studio,ticker,basis='owner',minority='',conf='high',notes='': dict(studio=studio,ticker=ticker,status='listed',basis=basis,minority=minority,conf=conf,notes=notes)
P=lambda studio,owner,minority='',conf='high',notes='': dict(studio=studio,ticker='',status='unlisted/private',basis='owner',minority=minority,conf=conf,notes=notes,owner=owner)
C=lambda notes='Twitch non-game category': dict(studio='',ticker='',status='category',basis='',minority='',conf='high',notes=notes,owner='n/a')
X=lambda studio,owner,notes,conf='medium': dict(studio=studio,ticker='',status='excluded (listed-but-unusable/ambiguous)',basis='',minority='',conf=conf,notes=notes,owner=owner)
EA_NOTE='EA was taken private by PIF/Silver Lake/Affinity; deal closed 2026-08-04, Nasdaq trading suspended 2026-08-05 (no price series)'
EA=lambda studio='Electronic Arts': dict(studio=studio,ticker='',status='unlisted/private',basis='owner',minority='',conf='high',notes=EA_NOTE,owner='Electronic Arts (private: PIF/Silver Lake/Affinity consortium)')
MSFT=lambda s,n='': L(s,'MSFT',notes=n); TC=lambda s,n='',conf='high',basis='owner': L(s,'0700.HK',basis=basis,conf=conf,notes=n)
NIN=lambda s='Nintendo',n='': L(s,'7974.T',notes=n)
POKE='Pokemon IP co-owned by Nintendo/Game Freak/Creatures via The Pokemon Company (Nintendo ~32%); Nintendo publishes/distributes Pokemon software, mapped to Nintendo on publisher basis'
EPIC_MIN='Tencent ~28-40% minority, Sony & Disney minority stakes in Epic'
M = {
 # categories
 **{k:C() for k in ['just chatting','irl','slots','virtual casino','sports','asmr','art','djs','special events','always on','zevent','retro','music','pools, hot tubs, and beaches','talk shows & podcasts','software and game development','animals, aquariums, and zoos','chess','games + demos','poker','crypto','co-working & studying','crosswords']},
 'creatorsmp': C('Twitch event category (creator Minecraft SMP); not a product, excluded'),
 'marbles on stream': P('Pixel by Pixel Studios','Pixel by Pixel Studios (private)',conf='medium'),
 # Microsoft
 'world of warcraft':MSFT('Blizzard'),'overwatch':MSFT('Blizzard'),'diablo iv':MSFT('Blizzard'),'hearthstone':MSFT('Blizzard'),
 'warcraft iii':MSFT('Blizzard'),'heroes of the storm':MSFT('Blizzard'),'call of duty: warzone':MSFT('Activision'),
 'call of duty: black ops 7':MSFT('Activision/Treyarch'),'call of duty: modern warfare 4':MSFT('Activision/Infinity Ward'),
 'minecraft':MSFT('Mojang'),'minecraft dungeons ii':MSFT('Mojang','Launched 2026-09-29'),'gears of war: e-day':MSFT('The Coalition','Early access 2026-10-01; full launch 2026-10-06'),
 'sea of thieves':MSFT('Rare'),'age of empires ii':MSFT('World\'s Edge/Forgotten Empires (licensed)'),
 # Take-Two
 'grand theft auto v':L('Rockstar Games','TTWO'),'grand theft auto: san andreas':L('Rockstar Games','TTWO'),'red dead redemption ii':L('Rockstar Games','TTWO'),'nba 2k27':L('2K / Visual Concepts','TTWO'),
 # Tencent (controlling)
 'league of legends':TC('Riot Games'),'valorant':TC('Riot Games'),'teamfight tactics':TC('Riot Games'),
 'arena breakout: infinite':TC('MoreFun Studios (Tencent)'),'delta force':TC('TiMi Studio (Tencent)'),
 'path of exile':TC('Grinding Gear Games','Tencent majority owner since 2018'),'path of exile 2':TC('Grinding Gear Games','Tencent majority owner since 2018'),
 'warframe':TC('Digital Extremes','Wholly owned via Leyou (acquired 2020)'),
 'dune: awakening':TC('Funcom','Funcom wholly owned by Tencent since 2020'),'conan exiles':TC('Funcom','Funcom wholly owned by Tencent since 2020'),
 'clash royale':TC('Supercell','Tencent-led consortium owns ~81% of Supercell',conf='medium'),
 'wuthering waves':TC('Kuro Games','Tencent became controlling (~51%) shareholder of Kuro in 2023',conf='medium'),
 # Ubisoft
 'rainbow six siege':L('Ubisoft Montreal','UBI.PA',minority='Tencent holds 25% of Ubisoft\'s Vantage Studios subsidiary + ~10% of Ubisoft via Guillemot holding'),
 "tom clancy's the division 2":L('Massive Entertainment','UBI.PA'),
 'heroes of might and magic iii: the restoration of erathia':L('NWC/3DO (IP now Ubisoft)','UBI.PA',conf='medium'),
 # NetEase
 'marvel rivals':L('NetEase Games','NTES'),'once human':L('Starry Studio (NetEase publisher)','NTES',basis='publisher',conf='medium'),'where winds meet':L('Everstone Studio (NetEase)','NTES'),
 # NCSoft
 'aion 2':L('NC (NCSoft)','036570.KS',notes='Korea launch Nov-2025; global Early Access 2026-09-30, global launch 2026-10-05'),
 'guild wars 2':L('ArenaNet (NC subsidiary)','036570.KS'),
 # Konami
 'silent hill: townfall':L('Screen Burn','9766.T',basis='owner',notes='IP owner + co-publisher (with private Annapurna Interactive). 48h deluxe early access 2026-09-22, launch 2026-09-24'),
 'silent hill 2':L('Bloober Team (dev)','9766.T'),'yu-gi-oh! master duel':L('Konami','9766.T'),
 # Capcom
 'street fighter 6':L('Capcom','9697.T'),'onimusha: way of the sword':L('Capcom','9697.T'),'monster hunter wilds':L('Capcom','9697.T'),
 # Krafton
 'pubg: battlegrounds':L('PUBG Studios','259960.KS',minority='Tencent ~13-14% minority in Krafton'),
 'last epoch':L('Eleventh Hour Games','259960.KS',notes='Krafton acquired majority of EHG in 2024',conf='medium'),
 'mimesis':L('ReLU Games (Krafton studio)','259960.KS'),
 # Roblox
 'roblox':L('Roblox','RBLX'),
 # Nintendo
 "fire emblem: fortune's weave":NIN('Intelligent Systems','Launched 2026-09-17 (Switch 2)'),'mario kart world':NIN(),'super mario maker 2':NIN(),
 'the legend of zelda: ocarina of time':NIN(),'super mario party jamboree: nintendo switch 2 edition + jamboree tv':NIN(),
 'pokémon firered/leafgreen':L('Game Freak','7974.T',basis='publisher',conf='medium',notes=POKE),'pokémon gold version':L('Game Freak','7974.T',basis='publisher',conf='medium',notes=POKE),
 'pokémon':L('Game Freak / TPC','7974.T',basis='publisher',conf='low',notes='Generic Pokemon category. '+POKE),
 'pokémon champions':L('The Pokemon Works','7974.T',basis='publisher',conf='low',notes=POKE),
 'pokémon trading card game':X('The Pokemon Company','The Pokemon Company (private; Nintendo ~32% minority)','Physical TCG category; TPC private, Nintendo only minority holder'),
 # Sony
 "marvel's wolverine":L('Insomniac Games','6758.T',notes='Launched 2026-09-15 (PS5). Sony ADR SONY also available'),
 'destiny 2':L('Bungie','6758.T'),'the last of us part ii remastered':L('Naughty Dog','6758.T'),
 # Square Enix
 'final fantasy xiv online':L('Square Enix','9684.T'),'kingdom hearts hd 1.5 + 2.5 remix':L('Square Enix','9684.T'),'kingdom hearts ii final mix':L('Square Enix','9684.T'),
 'romancing saga 3':L('Square Enix','9684.T'),"dragon quest heroes: torneko's mystery dungeon classic hd":L('Square Enix (Chunsoft orig.)','9684.T',conf='medium'),
 # Sega
 'total war: warhammer iii':L('Creative Assembly','6460.T',notes='Warhammer IP licensed from Games Workshop'),'alien: isolation':L('Creative Assembly','6460.T'),
 # Bandai Namco
 'tekken 8':L('Bandai Namco','7832.T'),'ace combat 8: wings of theve':L('Bandai Namco Aces','7832.T',notes='Deluxe early access 2026-09-29, launch 2026-10-02'),
 'the blood of dawnwalker':L('Rebel Wolves (private)','7832.T',basis='publisher',conf='medium',notes='Developer/IP owner Rebel Wolves is private; Bandai Namco is publisher - mapped on publisher basis'),
 # Kadokawa
 'elden ring':L('FromSoftware','9468.T',basis='owner (IP)',minority='Sony ~10% of Kadokawa; Tencent 16.25% of FromSoftware',notes='Published by Bandai Namco (7832.T); mapped to IP owner FromSoftware/Kadokawa'),
 'shiren the wanderer: the mystery dungeon of serpentcoil island':L('Spike Chunsoft (Dwango/Kadokawa)','9468.T'),
 # Everplay
 'wardogs':L('BULKHEAD','EVPL.L',basis='publisher',minority='Everplay holds a stake in Super Media Group (BULKHEAD parent)',notes='Published by Team17 (Everplay); Early Access 2026-09-10 (1M copies day 1 per RNS)'),
 # CD Projekt
 'the witcher 3: wild hunt':L('CD Projekt Red','CDR.WA'),'the witcher 3: wild hunt remastered':L('CD Projekt Red','CDR.WA',notes='Free remaster upgrade launched 2026-09-29'),
 # Paradox
 'transport fever 3':L('Urban Games','PDX.ST',basis='publisher',notes='Launched 2026-09-29'),
 # Nexon
 'arc raiders':L('Embark Studios','3659.T'),
 # Remedy
 'control resonant':L('Remedy Entertainment','REMEDY.HE',notes='Self-published; Annapurna co-financing. Launch 2026-09-24 (48h deluxe early access 2026-09-22)'),
 # Coffee Stain
 'valheim':L('Iron Gate','COFFEE-B.ST',notes='Coffee Stain Group spun off from Embracer, listed 2025-12-11'),
 # tinyBuild
 'graveyard keeper ii':L('Lazy Bear Games','TBLD.L',basis='publisher',notes='Launched 2026-09-22'),
 # Korea others
 'black desert':L('Pearl Abyss','263750.KQ'),'marvel contest of champions':L('Kabam (Netmarble)','251270.KS'),
 'r2 online: reign of revolution':L('Webzen','069080.KQ',conf='medium'),
 # Sweden others
 'albion online':L('Sandbox Interactive (Stillfront)','SF.ST'),'palia':L('Singularity 6 / Daybreak (EG7)','EG7.ST',conf='medium',notes='Daybreak acquired Palia 2024'),
 'payday 3':L('Starbreeze','STAR-B.ST'),
 # Hasbro
 'magic: the gathering':L('Wizards of the Coast','HAS',notes='Twitch category (MTG Arena + paper)'),'dungeons & dragons':L('Wizards of the Coast','HAS',conf='medium',notes='Twitch category (tabletop/D&D games)'),
 # Others listed
 'nivalis nights':L('ION LANDS','DIB.MI',basis='publisher',notes='Published by 505 Games (Digital Bros)'),
 'ark: survival ascended':L('Studio Wildcard','SNAL',basis='publisher',conf='medium',notes='Snail Inc. is publisher/licensee'),
 'warhammer 40,000: space marine ii':L('Saber Interactive (private)','ALPUL.PA',basis='publisher',conf='medium',notes='Published by Focus/Pullup; dev Saber private'),
 'nte: neverness to everness':L('Hotta Studio (Perfect World)','002624.SZ',conf='medium'),
 # Excluded listed-but-unusable
 'lego batman: legacy of the dark knight':X('TT Games / WB Games','Warner Bros. Discovery -> Paramount Skydance (merger closing ~Oct 2026)','WBD in merger-arb (price pinned to deal terms); excluded'),
 'the lord of the rings: gollum':X('Daedalic Entertainment','Daedalic (ownership uncertain) / Nacon co-publisher','Ownership unclear; tiny, excluded',conf='low'),
 'z1: battle royale':X('Community revival (IP: Daybreak/EG7)','Daybreak/EG7 IP; community-run revival','No publisher revenue; excluded'),
 # EA (private since Aug 2026)
 'ea sports fc 27':EA(),'ea sports fc 26':EA(),'madden nfl 27':EA('EA Tiburon'),'apex legends':EA('Respawn'),'battlefield 6':EA('Battlefield Studios'),
 # private
 'counter-strike':P('Valve','Valve (private)'),'dota 2':P('Valve','Valve (private)'),'deadlock':P('Valve','Valve (private)'),
 'fortnite':P('Epic Games','Epic Games (private)',EPIC_MIN),'rocket league':P('Psyonix (Epic)','Epic Games (private)',EPIC_MIN),'fall guys':P('Mediatonic (Epic)','Epic Games (private)',EPIC_MIN),
 'rust':P('Facepunch','Facepunch Studios (private)'),'genshin impact':P('miHoYo/HoYoverse','miHoYo (private)'),'honkai: star rail':P('miHoYo/HoYoverse','miHoYo (private)'),
 'aniimo':P('Pawprint Studio','FunPlus (private)',notes='Launched 2026-09-16'),'escape from tarkov':P('Battlestate Games','Battlestate (private)'),'escape from tarkov: arena':P('Battlestate Games','Battlestate (private)'),
 'dead by daylight':P('Behaviour Interactive','Behaviour (private)'),'world of tanks':P('Wargaming','Wargaming (private)'),'world of warships':P('Wargaming','Wargaming (private)'),
 'among us':P('Innersloth','Innersloth (private)'),"no man's sky":P('Hello Games','Hello Games (private)'),'7 days to die':P('The Fun Pimps','The Fun Pimps (private)'),
 'tibia':P('CipSoft','CipSoft (private)'),'halloween: the game':P('IllFonic','IllFonic (private), co-pub Gun Interactive (private)',notes='Launched 2026-09-08'),
 "i'm only sleeping":P('Einoo (AGS freeware, 2005)','n/a (freeware)',conf='low',notes='Twitch category; likely used for sleep streams'),
 'active matter':P('Matter Team / Gaijin','Gaijin Entertainment (private)',notes='Launched 2026-09-15'),'the auction game':P('unknown indie','unknown (private)',conf='low'),
 'old school runescape':P('Jagex','Jagex (private; CVC/Haveli funds)'),'runescape: dragonwilds':P('Jagex','Jagex (private; CVC/Haveli funds)'),
 'a weird game about sausage':P('indie','indie (private)',conf='low'),'safari cannon':P('indie','indie (private)',conf='low'),'big walk':P('House House','House House (private)',conf='medium'),
 'teach my little sister how to drive':P('indie','indie (private)',conf='low'),'z1 battle royale':P('community','n/a'),
 'find the needle':P('indie','indie (private)',conf='low'),'how to fish':P('Dazed Games','Dazed Games (private)'),'night record: thin walls':P('Althera','Althera (private)'),
 'rv there yet?':P('Nuggets Entertainment','private',conf='medium'),'happy wheels':P('Fancy Force','private',conf='medium'),
 'dawson oaks trailer park':P('indie','indie (private)',conf='low'),'lego party!':P('SMG Studio / Fireshine','private',conf='medium'),'end of abyss':P('indie','indie (private)',conf='low'),
 'phasmophobia':P('Kinetic Games','private'),'dayz':P('Bohemia Interactive','private'),'tcg card shop simulator':P('OPNeon Games','private',conf='medium'),'vrchat':P('VRChat Inc.','private'),
 'dressmaker (2026)':P('Cozy Lives / Free Lives','private'),'dressmaker':P('Cozy Lives / Free Lives','private',notes='Launched 2026-09-21'),
 'waterpark simulator':P('indie','private',conf='low'),'meccha chameleon':P('indie','private',conf='low'),'watch your plastic duck':P('NewOldMax','private'),
 'orbitals':P('Shapefarm / Kepler','private',conf='medium'),'iracing':P('iRacing.com','private'),'rematch':P('Sloclap / Kepler Interactive','private',minority='NetEase minority in Kepler',conf='medium'),
 'mobile legends: bang bang':P('Moonton','ByteDance (private)'),'super battle golf':P('indie','private',conf='low'),'hunt: showdown 1896':P('Crytek','Crytek (private)'),
 'digdigdrill':P('indie','private',conf='low'),'core keeper':P('Pugstorm / Fireshine','private',conf='medium'),'animaly bar: no humanity!':P('indie','private',conf='low'),
 'taro is back':P('indie','private',conf='low'),'shift at midnight':P('indie','private',conf='low'),'five hearts under one roof 2':P('indie VN','private',conf='low'),
 'bombanana!':P('indie','private',conf='low'),'mimic party':P('indie','private',conf='low'),'star wars: galactic racer':P('Fuse Games / Secret Mode','Secret Mode (private)',conf='medium',notes='Launches 2026-10-06; Star Wars IP licensed from Disney'),
 'dofus touch':P('Ankama','Ankama (private)'),'traffic stop anomaly':P('indie','private',conf='low'),'woman simulator':P('indie','private',conf='low'),
 'alchemy factory':P('indie','private',conf='low'),"don't drop the cake":P('indie','private',conf='low'),'anomaly company':P('indie','private',conf='low'),
 'star citizen':P('Cloud Imperium Games','CIG (private)'),'dub together':P('indie','private',conf='low'),'normal golf game':P('indie','private',conf='low'),
 'geometry dash':P('RobTop Games','private'),'the unworthy':P('indie','private',conf='low'),'rehaunted':P('indie','private',conf='low'),
 'stardew valley':P('ConcernedApe','private'),"baldur's gate 3":P('Larian Studios','Larian (private)',minority='Tencent ~30% minority'),'771':P('indie','private',conf='low'),
 'terraria':P('Re-Logic','private'),'mordhau':P('Triternion','private'),'jinro metropolis':P('indie','private',conf='low'),
 'we were here expeditions: the friendship':P('Total Mayhem Games','private',conf='medium'),'shroom and gloom':P('indie','private',conf='low'),
 'big ambitions':P('Hovgaard Games','private'),'snuggle nightmare':P('indie','private',conf='low'),'hollow knight: silksong':P('Team Cherry','private'),
 'mortal shell ii':P('Cold Symmetry / Playstack','Playstack (private)'),'project zomboid':P('The Indie Stone','private'),
}

def main():
    files=sorted(glob.glob(f'{ROOT}/data/snapshots/*.json'))
    seen=defaultdict(lambda: dict(names=set(),pubs=set(),days=0,max_h=0.0,sum_h=0.0))
    for f in files:
        for r in json.load(open(f))['games']:
            k=norm(r['game']); s=seen[k]; s['names'].add(r['game']); s['pubs'].add(r.get('publisher') or ''); s['days']+=1
            h=r.get('twitch_hours_1d') or 0; s['max_h']=max(s['max_h'],h); s['sum_h']+=h
    rows=[]; missing=[]
    for k,s in sorted(seen.items(), key=lambda x:-x[1]['max_h']):
        m=M.get(k)
        if m is None: missing.append(k); continue
        t=m['ticker']; parent=TICKERS[t][0] if t else m.get('owner','')
        rows.append(dict(game_key=k, game_names=' | '.join(sorted(s['names'])), original_publisher_tag=' | '.join(sorted(p for p in s['pubs'] if p)),
            studio_or_developer=m['studio'], ultimate_owner=parent, ticker=t, exchange=TICKERS[t][1] if t else '', local_benchmark=TICKERS[t][2] if t else '',
            status=m['status'], mapping_basis=m['basis'], minority_stakes=m['minority'], confidence=m['conf'], notes=m['notes'],
            snapshot_days_present=s['days'], max_twitch_hours_1d=int(s['max_h'])))
    with open(f'{ROOT}/analysis/game_ticker_map.csv','w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print('rows',len(rows),'missing',missing)
    from collections import Counter
    print(Counter(r['status'] for r in rows)); print('tickers',len({r['ticker'] for r in rows if r['ticker']}))
if __name__=='__main__': main()
