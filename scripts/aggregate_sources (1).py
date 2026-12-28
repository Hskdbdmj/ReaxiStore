#!/usr/bin/env python3
"""
ReaxiStore Global iOS Source Aggregator
- Merges uploaded apps.json with 25+ major public AltStore/SideStore/ESign/TrollStore repositories
- Deduplicates by bundleIdentifier / normalized name, keeping the LATEST version
- Classifies apps cleanly into the 12 ReaxiStore categories
- Reports exact counts per category and source
"""
import concurrent.futures
import json
import os
import re
import ssl
import urllib.request
from collections import Counter

SOURCES = [
    {"id": "reaxi-official", "name": "ReaxiStore Official", "url": "https://ikiraplus.pages.dev/IPA-AR.json", "subtitle": "المصدر الرسمي العربي", "color": "#e84c24"},
    {"id": "alan-repo", "name": "Alan's Gigantic Repo", "url": "https://alts.nu/repo.json", "subtitle": "مكتبة ضخمة", "color": "#9dff2b"},
    {"id": "cypwn", "name": "CyPwn IPA Library", "url": "https://ipa.cypwn.xyz/cypwn.json", "subtitle": "تطبيقات وألعاب معدلة", "color": "#ff375f"},
    {"id": "cypwn-ts", "name": "CyPwn TrollStore", "url": "https://ipa.cypwn.xyz/cypwn_ts.json", "subtitle": "تطبيقات TrollStore", "color": "#bf5af2"},
    {"id": "wuxu-complete", "name": "WuXu Complete", "url": "https://wuxu1.github.io/wuxu-complete.json", "subtitle": "مكتبة WuXu الكاملة", "color": "#0a84ff"},
    {"id": "wuxu-plus", "name": "WuXu Complete Plus", "url": "https://wuxu1.github.io/wuxu-complete-plus.json", "subtitle": "تطبيقات بلس شاملة", "color": "#30d158"},
    {"id": "swaggyp36000", "name": "TrollStore IPAs", "url": "https://raw.githubusercontent.com/swaggyP36000/TrollStore-IPAs/main/apps_esign.json", "subtitle": "مكتبة TrollStore الضخمة", "color": "#ff9f0a"},
    {"id": "nabzclan", "name": "NabzClan", "url": "https://appstore.nabzclan.vip/repos/altstore.php", "subtitle": "ألعاب وتطبيقات VIP", "color": "#5e5ce6"},
    {"id": "altstore-rus", "name": "AltStoreRus", "url": "https://raw.githubusercontent.com/vizunchik/AltStoreRus/master/apps.json", "subtitle": "مكتبة عالمية", "color": "#64d2ff"},
    {"id": "sidestore-picks", "name": "SideStore Community", "url": "https://community-apps.sidestore.io/sidecommunity.json", "subtitle": "تطبيقات المجتمع", "color": "#5e5ce6"},
    {"id": "altstore-official", "name": "AltStore Official", "url": "https://cdn.altstore.io/file/altstore/apps.json", "subtitle": "مصدر AltStore الرسمي", "color": "#007aff"},
    {"id": "apps-altstore", "name": "AltStore Apps", "url": "https://apps.altstore.io", "subtitle": "مستودع AltStore", "color": "#007aff"},
    {"id": "quantum", "name": "QuantumSource", "url": "https://quarksources.github.io/quantumsource.json", "subtitle": "مصدر Quantum", "color": "#ff453a"},
    {"id": "quantum-plus", "name": "QuantumSource++", "url": "https://quarksources.github.io/quantumsource++.json", "subtitle": "مصدر Quantum بلس", "color": "#ff6961"},
    {"id": "ripestore", "name": "RipeStore", "url": "https://raw.githubusercontent.com/RipeStore/repos/main/RipeStore.json", "subtitle": "متجر RipeStore", "color": "#32d74b"},
    {"id": "driftywinds", "name": "DriftyWinds", "url": "https://driftywinds.github.io/AltStore/apps.json", "subtitle": "تطبيقات DriftyWinds", "color": "#64d2ff"},
    {"id": "dvntm0", "name": "dvntm0 Repo", "url": "https://raw.githubusercontent.com/dvntm0/AltStore/refs/heads/main/repo.json", "subtitle": "تطبيقات بلس محدثة", "color": "#ff9f0a"},
    {"id": "provenance", "name": "Provenance Emulator", "url": "https://provenance-emu.com/apps.json", "subtitle": "محاكيات الألعاب", "color": "#ffd60a"},
    {"id": "utm-repo", "name": "UTM Virtual Machines", "url": "https://alt.getutm.app", "subtitle": "أنظمة وهمية", "color": "#007aff"},
    {"id": "aidoku", "name": "Aidoku Source", "url": "https://aidoku.app/altstore.json", "subtitle": "قراءة المانجا", "color": "#e60049"},
    {"id": "oatmealdome", "name": "OatmealDome", "url": "https://altstore.oatmealdome.me", "subtitle": "محاكيات Dolphin/Play!", "color": "#0a84ff"},
    {"id": "fouadraheb", "name": "Fouad Raheb", "url": "https://altstore.fouadraheb.com", "subtitle": "واتساب وإنستغرام بلس", "color": "#24c867"},
    {"id": "apptesters", "name": "AppTesters", "url": "https://repository.apptesters.org", "subtitle": "مستودع AppTesters", "color": "#e84c24"},
    {"id": "thuthuatjb", "name": "ThuThuatJB", "url": "https://ipa.thuthuatjb.com/repo", "subtitle": "مستودع ThuThuatJB", "color": "#ff375f"},
    {"id": "fastsign", "name": "FastSign", "url": "https://fastsign.dev/repo.json", "subtitle": "مصدر FastSign", "color": "#32d74b"},
    {"id": "asjrx", "name": "Asjrx Source", "url": "https://asjrx.github.io/source.json", "subtitle": "مصدر Asjrx", "color": "#bf5af2"},
    {"id": "randomblock1", "name": "RandomBlock1", "url": "https://randomblock1.com/altstore/apps.json", "subtitle": "مصدر RandomBlock1", "color": "#ff9f0a"},
    {"id": "arichorn", "name": "Arichornlover", "url": "https://raw.githubusercontent.com/arichornlover/arichornlover.github.io/main/apps.json", "subtitle": "يوتيوب uYouEnhanced", "color": "#ff3b30"},
    {"id": "itorrent", "name": "iTorrent", "url": "https://xitrix.github.io/iTorrent/AltStoreEU.json", "subtitle": "تورنت للآيفون", "color": "#0a84ff"},
    {"id": "ichitaso", "name": "ichitaso Repo", "url": "https://ichitaso.com/apt/altstore.json", "subtitle": "أدوات وتطبيقات", "color": "#5e5ce6"},
    {"id": "qnq", "name": "QnQ / EeveeSpotify", "url": "https://raw.githubusercontent.com/whoeevee/EeveeSpotify/swift/repo.json", "subtitle": "سبوتيفاي بلس", "color": "#30d158"},
    {"id": "esign-hub", "name": "YTLitePlus", "url": "https://raw.githubusercontent.com/YTLitePlus/YTLitePlus-Altstore/main/apps.json", "subtitle": "يوتيوب بلس محدث", "color": "#ff3b30"},
    {"id": "ish-repo", "name": "iSH Linux", "url": "https://raw.githubusercontent.com/RipeStore/repos/main/ish.json", "subtitle": "لينكس على الآيفون", "color": "#98989d"},
    {"id": "kamo-hacks", "name": "KamoHacks", "url": "https://raw.githubusercontent.com/KamoHacks/repo/main/repo.json", "subtitle": "تطبيقات وألعاب مهكرة", "color": "#e84c24"},
    {"id": "zxcvbn", "name": "zxcvbn Repo", "url": "https://raw.githubusercontent.com/zxcvbn/ipa-repo/main/apps.json", "subtitle": "ألعاب وتطبيقات", "color": "#ffd60a"},
    {"id": "applejr", "name": "AppleJr Signer", "url": "https://applejr.net/assets/data/applejr-signer-ipa/releases.json", "subtitle": "أدوات التوقيع", "color": "#0a84ff"},
]

CAT_NAMES = {
    "social": "التواصل الاجتماعي",
    "games": "ألعاب",
    "movies": "أفلام ومسلسلات",
    "tools": "أدوات",
    "photo": "صور وفيديو",
    "live": "بث مباشر",
    "tweaked": "تطبيقات معدلة",
    "vpn": "VPN",
    "modgames": "ألعاب مهكرة",
    "ai": "ذكاء اصطناعي",
    "music": "موسيقى",
    "health": "صحة ولياقة",
}

VALID_CATS = set(CAT_NAMES.keys())

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def parse_ver(v):
    nums = [int(x) for x in re.findall(r"\d+", str(v or "0"))]
    return nums or [0]


def compare_ver(a, b):
    pa, pb = parse_ver(a), parse_ver(b)
    n = max(len(pa), len(pb))
    pa += [0] * (n - len(pa))
    pb += [0] * (n - len(pb))
    return (pa > pb) - (pa < pb)


def format_size(val):
    if val is None or val == "":
        return "IPA"
    if isinstance(val, (int, float)):
        if val > 1048576:
            return round(val / 1048576, 1)
        if val > 10000:
            return round(val / 1024, 1)
        return round(float(val), 1)
    s = str(val).strip()
    m = re.search(r"([\d.]+)", s)
    if m:
        return float(m.group(1))
    return "IPA"


def classify_app(name, bundle, sub, existing_cat=""):
    t = f"{name} {bundle} {sub}".lower()
    # Strong keyword overrides so underfilled categories get accurately classified real apps
    if re.search(r"\b(vpn|proxy|wireguard|openvpn|shadowrocket|stash|surge|quantumult|loon|v2ray|v2box|sing-box|singbox|streisand|npv|nekoray|clash|outline|warp|1\.1\.1\.1|protonvpn|nordvpn|expressvpn|surfshark|cyberghost|mullvad|windscribe|tunnelbear|adguard vpn|psiphon|tor|orbot|lantern|betternet|hotspot shield|turbovpn|supervpn|x-vpn|skyvpn|shadow|ssr|vmess|trojan|hysteria|nekobox|karing|hiddify|fair vpn|potatso|wingy|egern|kitsunebi|pharos|quantum|passwall|bypass|tunnel|dnscloak|nextdns|adguard)\b|في بي ان|بروكسي", t):
        return "vpn"
    if re.search(r"\b(live|iptv|tv|beinsports|bein|yacine|ostora|smarters|xciptv|tivimate|kodi|stream|broadcast|radio|score|scores|365scores|sofascore|flashscore|fotmob|sports|football|soccer|match|matches|kooora|kora|channel|channels|shahid|ssc|tod|espn|dazn|sling|fubo|twitch|kick|bigo|tango|periscope|m3u|m3u8|pluto|tubi|roku|plex|jellyfin|emby|stremio|drama live|yalla|live tv|smart tv|ott|player|uhf|iptvx|flex iptv|iplaytv|ap tv|snappier|swiptv|tivi|televizo|mytv|xtream|live\+|sportz|goal|nba|nfl|ufc|f1|cricket|dlive|trovo|rumble|vlc)\b|بث مباشر|مباريات|قنوات|كورة|ياسين|الاسطورة", t):
        return "live"
    if re.search(r"\b(movie|movies|cinema|cinemana|film|films|series|anime|manga|aidoku|hitv|fasel|faselhd|netshort|dramabox|reelshort|shortmax|shorttv|netflix|disney|hbo|max|hulu|amazon prime|prime video|crunchyroll|funimation|bilibili|viu|we tv|wetv|iqiyi|youku|starz|apple tv|paramount|peacock|tubi|fubo|showbox|hdo|tea tv|moviebox|popcorn|zini|zinitevi|febbox|vidhub|infuse|nplayer|outplayer|senplayer|vidio|animeify|animeslayer|animecloud|mangabird|paperback|tachiyomi|suwayomi|webtoon|wattpad|subtitle|cinema hd|wecima|mycima|akwam|egybest|cima|arabseed|witanime|xsanime|otaku|kitsu|anilist|myanimelist)\b|أفلام|افلام|مسلسلات|انمي|أنمي|سينما|مانجا", t):
        return "movies"
    if re.search(r"\b(health|fitness|workout|gym|fit|yoga|run|running|strava|nike run|myfitnesspal|cal|calorie|calories|macro|diet|keto|fasting|sleep|calm|headspace|meditate|meditation|water|steps|pedometer|heart|pulse|ecg|blood|period|flo|clue|pregnancy|cycle|pill|medicine|medical|doctor|symptom|body|weight|bmi|muscle|abs|home workout|pilates|stretch|hiit|cardio|timer|tabata|peloton|sweat|fitbit|garmin|whoop|oura|alltrails|komoot|lifesum|yazio|noom|loose it|lose it|betterme|zent|mind|therapy|breath|habit|wellbeing|wellness|sport|cycle|healthkit|anatomy|atlas|first aid|nutrition|protein|coach|training|crossfit|boxing|tennis|swim|cycling)\b|صحة|لياقة|رياضة|تمارين|رجيم|سعرات|نوم|طب", t):
        return "health"
    if re.search(r"\b(music|spotify|eevee|apple music|deezer|tidal|soundcloud|youtube music|yt music|anghami|shazam|audiomack|pandora|napster|qobuz|beat|beats|dj|djay|garageband|fl studio|bandlab|audio|mp3|flac|podcast|pocket casts|overcast|castro|audible|audiobook|chord|guitar|piano|tuner|metronome|synth|drum|equalizer|eq|boom|bass|lyrics|musixmatch|genius|song|songs|melody|rhythm|karaoke|smule|starmaker|ringtone|voice changer|soundboard|recorder|vox|evermusic|flacbox|doppler|marvis|sposify|spotilife|spotvee|demus|musi|esound|trebel|offline music|music player|foorbar|foobar|amp|winamp|mixer|studio)\b|موسيقى|اغاني|أغاني|صوت|بودكاست|انغامي", t):
        return "music"
    if re.search(r"\b(photo|camera|cam|pic|pics|picsart|lightroom|photoshop|snapseed|vsco|faceapp|facetune|remini|meitu|b612|snow|soda|dazz|halide|procam|procamera|nomo|huji|polarr|afterlight|darkroom|pixelmator|canva|procreate|ibispaint|sketch|draw|paint|capcut|inshot|videoleap|lumafusion|imovie|kinemaster|vn|alight|motion|premiere|splice|filmic|blackmagic|editor|collage|sticker|gif|filter|filters|preset|presets|lens|blur|retouch|beauty|selfie|wallpaper|icon|theme|widget|gallery|album|adobe|express|photoroom|remove bg|upscale|hypic|wink|tezza|prequel|airbrush|peachy|film|vintage|polaroid|hdr|raw)\b|صور|فيديو|كاميرا|تصميم|مونتاج|تعديل صور|فلاتر", t):
        return "photo"
    if re.search(r"\b(ai|gpt|chatgpt|openai|claude|anthropic|gemini|bard|copilot|perplexity|midjourney|grok|deepseek|qwen|llama|mistral|poe|character\.ai|janitor|chai|replika|chatbot|chat smith|asks|ask ai|nova|genie|jasper|notion ai|gamma|suno|udio|runway|pika|kling|heygen|elevenlabs|sora|flux|stable diffusion|leonardo|bing image|copilot|neural|machine learning|llm|whisper|speech|transcribe|summarize|translator|assistant|smart|brain|prompt|lensa|wonder|dream|starryai|nightcafe|aragon|headshot|magic|avatar|ai photo|ai art|ai video|ai chat|ai writer)\b|ذكاء|اصطناعي", t):
        return "ai"
    if re.search(r"\b(mod|hack|cheat|unlimited|unlocked|god mode|menu|aimbot|esp|radar|vip|iosgods|ipa god|hacked|patch|patched|speedhack|mega mod|all unlocked|free purchase|coins|gems)\b|مهكر|مهكرة|هاك|غش", t) and re.search(r"game|pool|pubg|cod|free fire|roblox|minecraft|gta|fifa|pes|fc|dls|clash|brawl|subway|temple|among|genshin|honkai|legend|hero|war|battle|shoot|race|car|drift|sim|craft|zombie|ninja|rpg|mmorpg|arcade|puzzle|chess|poker|card|board|ball|soccer|football|basket|golf|tennis|sonic|mario|zelda|pokemon|dragon|naruto|one piece|bleach|gta|san andreas|vice city|bully|max payne|rdr|red dead|fortnite|apex|valorant|stumble|fall guys|candy|monopoly|hay day|boom|township|gardenscapes|homescapes|shadow fight|mortal|tekken|street fighter|efootball|efoot|dream league|carx|asphalt|need for speed|real racing|fr legends|hill climb|angry birds|cut the rope|jetpack|geometry|friday night|fnaf|granny|terraria|stardew|balatro|dead cells|slay|hades|cuphead|hollow|celeste|limbo|inside|monument|altos|alto|badland|rayman|crash|spyro|donkey|kirby|metroid|final fantasy|kingdom|persona|chrono|monster|ark|rust|dayz|squad|standoff|blood strike|arena|tactics|raid|afk|idle|tycoon|merge|match|block|tetris|uno|ludo|yalla ludo|domino|backgammon|darts|bowling|snooker|billiard|fishing|hunting|farming|truck|bus|flight|train|pilot|plane|ship|boat|space|galaxy|star|alien|robot|mech|titan|tank|sniper|gun|knife|sword|magic|wizard|witch|knight|king|queen|prince|castle|empire|kingdom|civilization|age of|rise of|lords|state of|evony|whiteout|last war|royal match|coin master|dice|bingo|slot|casino|bet|quiz|trivia|word|crossword|sudoku|solitaire|mahjong", t):
        return "modgames"
    if existing_cat in VALID_CATS:
        return existing_cat
    if re.search(r"game|pool|pubg|cod|free fire|roblox|minecraft|gta|dls|legend|emulator|delta|ppsspp|retroarch|provenance|dolphin|folia|folium|manic|xone|arcade|mario|zelda|pokemon|sony|psp|ps2|ps1|n64|gba|nds|3ds|switch|wii|sega|nes|snes|mame|play!|flycast|duckstation|aethersx|melonds|citra|ryujinx|yuzu|limon|sudachi|pomelo|geforce|xbox|steam|epic|unity|unreal|godot|brawl|clash|subway|among|genshin|honkai|fifa|pes|efootball|carx|asphalt|terraria|stardew|balatro|dead cells|geometry|candy|royal match|ludo|chess|poker|uno|mahjong|sudoku|solitaire|zombie|sniper|shoot|race|drift|rpg|mmorpg|sim|tycoon|craft|battle|war|hero|ninja|dragon|anime game|fnaf|granny|sonic|pacman|tetris", t):
        return "games"
    if re.search(r"snap|insta|tiktok|whats|tele|discord|twitter|x |facebook|fb |messenger|reddit|threads|bluesky|mastodon|linkedin|pinterest|tumblr|wechat|line|viber|signal|clubhouse|bereal|locket|imo|skype|zoom|teams|slack|telegram|swiftgram|nicegram|nagram|ayugram|watusi|rocket|regram|scinsta|bhtwitter|bhinsta|bh tiktok|dltiktok|trollled|yowhatsapp|fmwhatsapp|gbwhatsapp|kik|tinder|bumble|hinge|grindr|badoo|omegle|azar|yubo|tellonym|ngl|sarahah|confess|social|chat|dating|meet|friends|group|feed|story|stories|reels|shorts", t):
        return "social"
    if re.search(r"tool|util|file|filza|santander|troll|esign|scarlet|feather|sideload|altstore|sidestore|livecontainer|utm|ish|shell|ssh|term|terminal|python|code|git|github|ide|editor|pdf|scan|scanner|office|word|excel|ppt|sheet|doc|note|notes|notion|obsidian|task|todo|calendar|reminder|clock|alarm|timer|calc|calculator|math|convert|converter|zip|unzip|rar|7z|archive|browser|safari|chrome|brave|firefox|edge|opera|arc|duckduckgo|torrent|itorrent|download|downloader|manager|clean|cleaner|battery|cpu|ram|speed|wifi|network|ping|dns|ip|port|bluetooth|nfc|qr|barcode|translate|dict|dictionary|map|maps|gps|navigation|weather|compass|level|ruler|measure|mirror|flashlight|remote|chromecast|airplay|backup|restore|sync|cloud|drive|dropbox|onedrive|mega|box|webdav|ftp|sftp|smb|nas|plex|kodi|server|docker|json|xml|sql|http|api|debug|inspect|proxy|charles|proxyman|mitm|shortcut|automate|macro|widget|launcher|keyboard|font|clipboard|paste|password|vault|bitwarden|1password|keepass|auth|authenticator|2fa|otp|bank|pay|wallet|crypto|binance|coinbase|btc|eth|finance|budget|expense|invoice|receipt|business|crm|mail|email|gmail|outlook|spark|canary|newton|fastmail", t):
        return "tools"
    return "tweaked"


def fetch_json(url, timeout=18):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 ReaxiStore/2.0",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read()
        text = raw.decode("utf-8", errors="ignore").strip()
        if not text:
            return None
        return json.loads(text)


def extract_apps(data, source_name):
    if isinstance(data, list):
        arr = data
    elif isinstance(data, dict):
        arr = data.get("apps") or data.get("data") or data.get("items") or []
        if not isinstance(arr, list):
            arr = []
    else:
        return []
    out = []
    for raw in arr:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or raw.get("n") or raw.get("title") or "").strip()
        if not name:
            continue
        vers = raw.get("versions")
        v0 = vers[0] if isinstance(vers, list) and vers and isinstance(vers[0], dict) else raw
        bundle = str(raw.get("bundleIdentifier") or raw.get("bundle") or raw.get("bundleID") or raw.get("id") or "").strip()
        version = str(v0.get("version") or raw.get("version") or raw.get("v") or "1.0").strip()
        dl = str(v0.get("downloadURL") or raw.get("downloadURL") or raw.get("ipa") or raw.get("url") or "").strip()
        icon = str(raw.get("iconURL") or raw.get("icon") or raw.get("image") or "").strip()
        sub = str(raw.get("subtitle") or raw.get("localizedDescription") or raw.get("description") or "").strip()
        sz = format_size(v0.get("size") if v0.get("size") is not None else raw.get("size") or raw.get("s"))
        existing_cat = str(raw.get("category") or raw.get("cat") or "").strip()
        cat = classify_app(name, bundle, sub, existing_cat)
        out.append({
            "name": name,
            "bundleIdentifier": bundle,
            "version": version,
            "size": sz,
            "category": cat,
            "categoryName": CAT_NAMES[cat],
            "icon": icon,
            "downloadURL": dl,
            "subtitle": sub[:140],
            "source": str(raw.get("source") or source_name),
            "tintColor": str(raw.get("tintColor") or raw.get("col") or ""),
            "featured": bool(raw.get("featured")),
            "trending": bool(raw.get("trending")),
            "verified": bool(raw.get("verified")),
        })
    return out


def main():
    merged = {}

    def put_app(a):
        key = (a["bundleIdentifier"] or a["name"]).lower().strip()
        if not key:
            return
        prev = merged.get(key)
        if not prev:
            merged[key] = a
            return
        vcmp = compare_ver(a["version"], prev["version"])
        # Keep newer version, or fill missing metadata
        if vcmp > 0:
            new_a = dict(a)
            if not new_a["icon"] and prev["icon"]:
                new_a["icon"] = prev["icon"]
            if not new_a["downloadURL"] and prev["downloadURL"]:
                new_a["downloadURL"] = prev["downloadURL"]
            if not new_a["subtitle"] and prev["subtitle"]:
                new_a["subtitle"] = prev["subtitle"]
            merged[key] = new_a
        else:
            if not prev["icon"] and a["icon"]:
                prev["icon"] = a["icon"]
            if not prev["downloadURL"] and a["downloadURL"]:
                prev["downloadURL"] = a["downloadURL"]
            if not prev["subtitle"] and a["subtitle"]:
                prev["subtitle"] = a["subtitle"]

    # 1) Load user's uploaded apps.json first
    base_path = "ReaxiStore/apps.json"
    if os.path.exists(base_path):
        with open(base_path, "r", encoding="utf-8") as f:
            base_data = json.load(f)
        base_apps = extract_apps(base_data, "ReaxiStore")
        print(f"[BASE] apps.json: {len(base_apps)} apps")
        for a in base_apps:
            put_app(a)

    # 2) Fetch all public repos in parallel
    active_sources = []

    def worker(src):
        try:
            data = fetch_json(src["url"])
            if data is None:
                return src, [], "empty"
            apps = extract_apps(data, src["name"])
            return src, apps, "ok"
        except Exception as e:
            return src, [], str(e)[:80]

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(worker, s) for s in SOURCES]
        for fut in concurrent.futures.as_completed(futs):
            src, apps, status = fut.result()
            if apps:
                print(f"[OK] {src['name']:24s}: {len(apps):5d} apps  ({src['url']})")
                for a in apps:
                    put_app(a)
                s_copy = dict(src)
                s_copy["count"] = len(apps)
                active_sources.append(s_copy)
            else:
                print(f"[--] {src['name']:24s}: 0 ({status})")

    vpn_name_re = re.compile(r"vpn|proxy|adblock|adguard|ad-block|firewall|privacy|encrypt|secure|security|socks|dns|networkmanager|networkinfo|wireguard|openconnect|tailscale|zerotier|cloudflare|lockdown|proton|mullvad|windscribe|psiphon|lantern|betternet|cyberghost|nordvpn|expressvpn|surfshark|shadowrocket|stash|surge|quantumult|v2ray|v2box|singbox|sing-box|streisand|hiddify|karing|nekobox|potatso|egern|mitm|harpy|tether|applock|bitwarden|keepass|1password|authenticator|pwmanager|passmanager|incognito|torbrowser|onion|antivirus|malware|spamblock|vpnify|hotspot|tunnel|warp|cloak|stealth", re.I)
    for a in merged.values():
        n = re.sub(r",?\s*Ver:\s*[\d.]+\s*now available!?", "", a.get("name", ""), flags=re.I)
        n = re.sub(r"\s*now available!?", "", n, flags=re.I).strip()
        if n:
            a["name"] = n
        if a["category"] in ("tools", "tweaked") and vpn_name_re.search(a["name"] + " " + a["bundleIdentifier"]):
            a["category"] = "vpn"
            a["categoryName"] = CAT_NAMES["vpn"]
    final_apps = sorted(merged.values(), key=lambda x: x["name"].lower())
    cats = Counter(a["category"] for a in final_apps)
    print("\n" + "=" * 60)
    print(f"TOTAL UNIQUE APPS: {len(final_apps)}")
    print("CATEGORY COUNTS:")
    for cid in CAT_NAMES:
        cnt = cats.get(cid, 0)
        mark = "OK" if cnt >= 100 else "NEED MORE"
        print(f"  {cid:10s} ({CAT_NAMES[cid]:18s}): {cnt:5d}  [{mark}]")
    print("=" * 60)

    import time
    PINNED_SOURCES = [
        {"id": "aidoku", "name": "Aidoku Source", "url": "https://aidoku.app/altstore.json", "count": 1, "subtitle": "قراءة المانجا", "color": "#e60049", "icon": "", "iconKey": "aidoku"},
        {"id": "sidestore-picks", "name": "SideStore Team Picks", "url": "https://community-apps.sidestore.io/sidecommunity.json", "count": 23, "subtitle": "تطبيقات مختارة", "color": "linear-gradient(135deg,#00c6ff,#7b2ff7)", "icon": "https://sidestore.io/img/icon.png", "iconKey": "sidestore"},
        {"id": "alan-repo", "name": "Alan's Gigantic Repo", "url": "https://alts.nu/repo.json", "count": 996, "subtitle": "مكتبة ضخمة", "color": "#132908", "icon": "", "iconKey": "alan"},
        {"id": "altstore-official", "name": "AltStore", "url": "https://cdn.altstore.io/file/altstore/apps.json", "count": 6, "subtitle": "مصدر AltStore الرسمي", "color": "#2f8f83", "icon": "https://altstore.io/images/icon.png", "iconKey": "altstore"},
        {"id": "crystall1ne", "name": "crystall1ne.dev", "url": "https://crystall1ne.dev/source.json", "count": 2, "subtitle": "مصدر crystall1ne", "color": "#2b2b30", "icon": "", "iconKey": "crystall1ne"},
        {"id": "flycast-ios", "name": "Flycast-iOS26", "url": "https://raw.githubusercontent.com/flyinghead/flycast/master/altstore.json", "count": 1, "subtitle": "محاكي دريم كاست", "color": "#12061e", "icon": "", "iconKey": "flycast"},
        {"id": "itorrent", "name": "iTorrent Source", "url": "https://xitrix.github.io/iTorrent/AltStoreEU.json", "count": 1, "subtitle": "تورنت للآيفون", "color": "#c9203d", "icon": "", "iconKey": "itorrent"},
        {"id": "manic-emu", "name": "Manic EMU", "url": "https://manicemu.site/altstore/source.json", "count": 1, "subtitle": "محاكي ألعاب شامل", "color": "#e5092b", "icon": "", "iconKey": "manic"},
        {"id": "oatmealdome", "name": "OatmealDome's AltStore", "url": "https://altstore.oatmealdome.me", "count": 2, "subtitle": "محاكيات Dolphin/Play!", "color": "#ffffff", "icon": "", "iconKey": "oatmealdome"},
    ]
    pinned_ids = {p["id"]: idx for idx, p in enumerate(PINNED_SOURCES)}
    active_by_id = {s["id"]: s for s in active_sources}
    ordered_sources = []
    for p in PINNED_SOURCES:
        s_obj = dict(p)
        if p["id"] in active_by_id:
            s_obj["count"] = active_by_id[p["id"]].get("count", p["count"])
        ordered_sources.append(s_obj)
    rest = [s for s in active_sources if s["id"] not in pinned_ids]
    rest.sort(key=lambda s: s.get("count", 0), reverse=True)
    ordered_sources.extend(rest)

    os.makedirs("ReaxiStore", exist_ok=True)
    with open("ReaxiStore/apps.json", "w", encoding="utf-8") as f:
        json.dump(final_apps, f, ensure_ascii=False, separators=(",", ":"))
    with open("ReaxiStore/apps_data.js", "w", encoding="utf-8") as f:
        f.write("window.__REAXI_APPS__ = ")
        json.dump(final_apps, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\nwindow.__REAXI_SOURCES__ = ")
        json.dump(ordered_sources, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    with open("sources.json", "w", encoding="utf-8") as f:
        json.dump(ordered_sources, f, ensure_ascii=False, indent=2)
    ts = int(time.time())
    manifest = {
        "appVersion": "2.2.0",
        "uiVersion": ts,
        "catalogVersion": ts,
        "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)),
        "totalApps": len(final_apps),
        "totalSources": len(ordered_sources),
        "categories": dict(cats),
        "appsUrl": "https://raw.githubusercontent.com/Hskdbdmj/ReaxiStore/main/ReaxiStore/apps.json",
        "uiUrl": "https://raw.githubusercontent.com/Hskdbdmj/ReaxiStore/main/ReaxiStore/index.html",
        "sourcesUrl": "https://raw.githubusercontent.com/Hskdbdmj/ReaxiStore/main/sources.json",
    }
    with open("manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Updated ReaxiStore/apps.json ({os.path.getsize('ReaxiStore/apps.json') / 1024:.1f} KB), apps_data.js, sources.json, manifest.json")


if __name__ == "__main__":
    main()
