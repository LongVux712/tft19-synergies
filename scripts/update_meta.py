#!/usr/bin/env python3
"""
TFT Mùa 19 — Tự động cập nhật dữ liệu Meta (meta.json & meta-data.js).

Chế độ hoạt động (100% miễn phí, chỉ dùng thư viện chuẩn Python):
  1. Đồng bộ nhanh local (không cần API key):
       python scripts/update_meta.py --sync-js
     -> Đọc meta.json, kiểm tra hợp lệ và xuất lại meta-data.js (để chạy mượt trên file://).

  2. Tự động thống kê Meta từ Riot Games TFT API chính thức (GitHub Actions / máy cá nhân):
       RIOT_API_KEY=RGAPI-xxx python scripts/update_meta.py --platform kr --region asia
     -> Lấy dữ liệu trận Xếp Hạng Cao Thủ / Đại Cao Thủ / Thách Đấu Set 19 gần nhất,
        tính Avg Place, Top4%, trọng số Carry/Tank, tự phát hiện Core mới nổi
        và cập nhật tự động meta.json + meta-data.js.
     -> Nếu không có RIOT_API_KEY (hoặc key hết hạn), script tự rơi về chế độ --sync-js an toàn.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import itertools
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
META_JSON_PATH = ROOT_DIR / "meta.json"
META_JS_PATH = ROOT_DIR / "meta-data.js"

# Bản đồ đầy đủ 94 tướng TFT Mùa 19 (chuẩn hóa từ character_id của Riot API -> Tên Tiếng Việt trong index.html)
CANONICAL_CHAMPS = [
    "Elise", "Gnar", "Katarina", "Kayn", "Kennen", "Kobuko", "Lillia", "Neeko",
    "Olaf", "Sett", "Taric", "Varus", "Yunara", "Ziggs", "Zoe",
    "Annie", "Ashe", "Camille", "Ezreal", "Gragas", "Illaoi", "Jax", "Karthus",
    "Lucian", "Lulu", "Lux", "Nasus", "Qiyana", "Renata Glasc", "Renekton",
    "Samira", "Seraphine", "Tristana",
    "Amumu", "Bard", "Braum", "Briar", "Draven", "Ekko", "Evelynn", "Galio",
    "K'Sante", "Kai'Sa", "Malzahar", "Senna", "Swain", "Syndra", "Tibbers", "Viego",
    "Ahri", "Alistar", "Alune", "Aurora", "Garen", "Graves", "Jhin", "Jinx",
    "Kayle", "Leona", "Locke", "Mel", "Shyvana", "Thresh", "Vayne", "Ngộ Không",
    "Xayah", "Yasuo", "Yone", "Yorick", "Yuumi", "Zac",
    "Akali (K/DA)", "Akali (True Damage)", "Aphelios", "Dr. Mundo", "Gwen",
    "Janna", "Lee Sin", "Miss Fortune", "Mordekaiser", "Nidalee",
    "Nunu & Willump", "Pyke", "Rell", "Taliyah", "Teemo", "Twisted Fate",
    "Vi", "Vladimir", "Zeri",
    "Baron Nashor", "Rakan", "Smeech", "Sona",
]

CHAMP_COST = {
    "Elise": 1, "Gnar": 1, "Katarina": 1, "Kayn": 1, "Kennen": 1, "Kobuko": 1, "Lillia": 1, "Neeko": 1,
    "Olaf": 1, "Sett": 1, "Taric": 1, "Varus": 1, "Yunara": 1, "Ziggs": 1, "Zoe": 1,
    "Annie": 2, "Ashe": 2, "Camille": 2, "Ezreal": 2, "Gragas": 2, "Illaoi": 2, "Jax": 2, "Karthus": 2,
    "Lucian": 2, "Lulu": 2, "Lux": 2, "Nasus": 2, "Qiyana": 2, "Renata Glasc": 2, "Renekton": 2,
    "Samira": 2, "Seraphine": 2, "Tristana": 2,
    "Amumu": 3, "Bard": 3, "Braum": 3, "Briar": 3, "Draven": 3, "Ekko": 3, "Evelynn": 3, "Galio": 3,
    "K'Sante": 3, "Kai'Sa": 3, "Malzahar": 3, "Senna": 3, "Swain": 3, "Syndra": 3, "Tibbers": 3, "Viego": 3,
    "Ahri": 4, "Alistar": 4, "Alune": 4, "Aurora": 4, "Garen": 4, "Graves": 4, "Jhin": 4, "Jinx": 4,
    "Kayle": 4, "Leona": 4, "Locke": 4, "Mel": 4, "Shyvana": 4, "Thresh": 4, "Vayne": 4, "Ngộ Không": 4,
    "Xayah": 4, "Yasuo": 4, "Yone": 4, "Yorick": 4, "Yuumi": 4, "Zac": 4,
    "Akali (K/DA)": 5, "Akali (True Damage)": 5, "Aphelios": 5, "Dr. Mundo": 5, "Gwen": 5,
    "Janna": 5, "Lee Sin": 5, "Miss Fortune": 5, "Mordekaiser": 5, "Nidalee": 5,
    "Nunu & Willump": 5, "Pyke": 5, "Rell": 5, "Taliyah": 5, "Teemo": 5, "Twisted Fate": 5,
    "Vi": 5, "Vladimir": 5, "Zeri": 5,
    "Baron Nashor": 7, "Rakan": 7, "Smeech": 7, "Sona": 7,
}

TANK_NAMES = {
    "Elise", "Kennen", "Kobuko", "Lillia", "Olaf", "Sett", "Taric", "Annie",
    "Gragas", "Illaoi", "Jax", "Nasus", "Renekton", "Amumu", "Braum", "Ekko",
    "Galio", "K'Sante", "Swain", "Tibbers", "Alistar", "Garen", "Leona",
    "Shyvana", "Thresh", "Ngộ Không", "Yorick", "Zac", "Dr. Mundo",
    "Mordekaiser", "Nunu & Willump", "Rell", "Vi", "Baron Nashor", "Rakan",
}

# Không tự đề xuất các tướng mở khóa đặc thù cực khó làm bài tự phát hiện
HARD_SPECIAL_UNLOCKS = {"Smeech", "Sona", "Pyke", "Rakan", "Seraphine", "Baron Nashor"}

API_ALIASES = {
    "monkeyking": "Ngộ Không",
    "wukong": "Ngộ Không",
    "ngokhong": "Ngộ Không",
    "nunu": "Nunu & Willump",
    "nunuwillump": "Nunu & Willump",
    "drmundo": "Dr. Mundo",
    "mundo": "Dr. Mundo",
    "renata": "Renata Glasc",
    "renataglasc": "Renata Glasc",
    "ksante": "K'Sante",
    "kaisa": "Kai'Sa",
    "missfortune": "Miss Fortune",
    "twistedfate": "Twisted Fate",
    "leesin": "Lee Sin",
    "baronnashor": "Baron Nashor",
    "baron": "Baron Nashor",
    "akalikda": "Akali (K/DA)",
    "kdaakali": "Akali (K/DA)",
    "akalitruedamage": "Akali (True Damage)",
    "truedamageakali": "Akali (True Damage)",
    "akalitd": "Akali (True Damage)",
}


def compact_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


NAME_LOOKUP = {compact_key(n): n for n in CANONICAL_CHAMPS}
NAME_LOOKUP.update(API_ALIASES)


def map_riot_unit_name(character_id: str) -> str | None:
    raw = str(character_id or "").strip()
    if not raw:
        return None
    cleaned = re.sub(r"^(TFT\d+_|Set\d+_)", "", raw, flags=re.IGNORECASE)
    key = compact_key(cleaned)
    if key in NAME_LOOKUP:
        return NAME_LOOKUP[key]
    if "akali" in key:
        if "true" in key or "td" in key:
            return "Akali (True Damage)"
        return "Akali (K/DA)"
    return None


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 12, retries: int = 2):
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=headers or {"User-Agent": "TFT19-MetaUpdater/1.1"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                wait_s = min(15, max(1, int(e.headers.get("Retry-After", "3"))))
                print(f"[rate-limit] HTTP 429, chờ {wait_s}s rồi thử lại...")
                time.sleep(wait_s)
                continue
            raise


def write_meta_files(meta: dict) -> None:
    pretty_json = json.dumps(meta, ensure_ascii=False, indent=2) + "\n"
    META_JSON_PATH.write_text(pretty_json, encoding="utf-8")

    js_content = (
        "// Tự động đồng bộ từ meta.json (scripts/update_meta.py)\n"
        "// Giúp index.html nạp trực tiếp Meta mới nhất ngay cả khi mở qua file://\n"
        f"window.TFT19_LIVE_META = {pretty_json.rstrip()};\n"
    )
    META_JS_PATH.write_text(js_content, encoding="utf-8")


def load_existing_meta() -> dict:
    if not META_JSON_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy {META_JSON_PATH}")
    return json.loads(META_JSON_PATH.read_text(encoding="utf-8"))


def slugify_id(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "meta-core"


def aggregate_boards_into_meta(meta: dict, boards: list[tuple[int, int, set[str]]], source_label: str, detected_patch: str | None = None) -> dict:
    """Tính lại trọng số Carry/Tank, Avg Place/Top4% của các bài Core và tự phát hiện Core mới nổi."""
    champ_stats = collections.defaultdict(lambda: [0, 0, 0])  # [games, sum_place, top4_count]
    for placement, _level, units in boards:
        for cname in units:
            st = champ_stats[cname]
            st[0] += 1
            st[1] += placement
            if placement <= 4:
                st[2] += 1

    # 1. Cập nhật trọng số Carry / Tank (thang 4..12 theo avgPlace)
    new_carry_weights = dict(meta.get("carryWeights", {}))
    new_tank_weights = dict(meta.get("tankWeights", {}))
    for cname, (games, sum_p, _top4_c) in champ_stats.items():
        if games < 4:
            continue
        avg_p = sum_p / games
        score = max(4, min(12, round(12 - (avg_p - 3.5) * 4)))
        if cname in TANK_NAMES:
            new_tank_weights[cname] = score
        else:
            new_carry_weights[cname] = score

    # 2. Cập nhật chỉ số Avg Place / Top4% / Tier cho các bài Core hiện có
    updated_comps = []
    existing_core_sets = []
    for comp in meta.get("comps", []):
        core_list = [c for c in comp.get("core", []) if c in CHAMP_COST]
        if not core_list:
            continue
        core_set = set(core_list)
        existing_core_sets.append(core_set)
        matched = [(pl, lv) for pl, lv, units in boards if core_set.issubset(units)]
        comp_copy = dict(comp)
        comp_copy["core"] = core_list
        if len(matched) >= 3:
            avg_p = round(sum(pl for pl, _ in matched) / len(matched), 2)
            t4 = round(100.0 * sum(1 for pl, _ in matched if pl <= 4) / len(matched), 1)
            avg_lv = round(sum(lv for _, lv in matched) / len(matched))
            comp_copy["avgPlace"] = avg_p
            comp_copy["top4"] = t4
            comp_copy["level"] = max(7, min(9, avg_lv))
            comp_copy["tier"] = "S" if avg_p <= 4.25 else ("A" if avg_p <= 4.55 else "B")
        updated_comps.append(comp_copy)

    # 3. Tự phát hiện tối đa 2 Core mới nổi (3 tướng bậc 3–5 vàng) nếu khác biệt rõ với các bài sẵn có
    triple_stats = collections.defaultdict(lambda: [0, 0, 0, 0])  # [games, sum_place, top4, sum_level]
    for placement, level, units in boards:
        # Chỉ xét tướng bậc 3–5 vàng không thuộc nhóm khó mở khóa đặc thù
        core_cands = sorted(
            u for u in units
            if 3 <= CHAMP_COST.get(u, 1) <= 5 and u not in HARD_SPECIAL_UNLOCKS
        )
        if len(core_cands) < 3:
            continue
        # Giới hạn tổ hợp khi board có quá nhiều 4-5v
        if len(core_cands) > 7:
            core_cands = sorted(core_cands, key=lambda u: (-CHAMP_COST.get(u, 1), u))[:7]
        for comb in itertools.combinations(core_cands, 3):
            # Tránh 2 dạng Akali trong cùng core
            if "Akali (K/DA)" in comb and "Akali (True Damage)" in comb:
                continue
            st = triple_stats[comb]
            st[0] += 1
            st[1] += placement
            st[3] += level
            if placement <= 4:
                st[2] += 1

    emerging = []
    for comb, (games, sum_p, top4_c, sum_lv) in triple_stats.items():
        if games < 5:
            continue
        avg_p = sum_p / games
        if avg_p > 4.28:
            continue
        comb_set = set(comb)
        if any(len(comb_set & ex) >= 2 for ex in existing_core_sets):
            continue
        # Yêu cầu core mới có ít nhất 1 Tank và 1 Dmg để chơi thực tế
        tanks_in = sum(1 for u in comb if u in TANK_NAMES)
        dmgs_in = len(comb) - tanks_in
        if tanks_in == 0 or dmgs_in == 0:
            continue
        emerging.append((avg_p, -games, comb, games, top4_c, sum_lv))

    emerging.sort()
    added_emerging = 0
    for avg_p, _neg_g, comb, games, top4_c, sum_lv in emerging:
        if added_emerging >= 2:
            break
        comb_set = set(comb)
        if any(len(comb_set & ex) >= 2 for ex in existing_core_sets):
            continue
        existing_core_sets.append(comb_set)
        ordered = sorted(comb, key=lambda u: (1 if u in TANK_NAMES else 0, -CHAMP_COST.get(u, 1), u))
        avg_lv = max(8, min(9, round(sum_lv / games)))
        updated_comps.append({
            "id": f"auto-{slugify_id('-'.join(ordered[:2]))}",
            "name": f"{ordered[0]} / {ordered[1]} Flex",
            "tier": "S" if avg_p <= 4.18 else "A",
            "style": f"Fast {avg_lv}",
            "level": avg_lv,
            "avgPlace": round(avg_p, 2),
            "top4": round(100.0 * top4_c / games, 1),
            "core": ordered,
            "minTank": 2,
            "minDmg": 2,
            "mustTraits": {},
            "emblems": [],
            "note": f"Core mới nổi tự động phát hiện từ {games} ván rank cao (giữ 3 tướng lõi, xoay tròn hệ 0 dư)."
        })
        added_emerging += 1

    tier_rank = {"S": 0, "A": 1, "B": 2, "C": 3}
    updated_comps.sort(key=lambda c: (tier_rank.get(c.get("tier", "A"), 2), c.get("avgPlace") or 4.5))
    updated_comps = updated_comps[:12]

    meta["comps"] = updated_comps
    meta["carryWeights"] = new_carry_weights
    meta["tankWeights"] = new_tank_weights
    if detected_patch:
        meta["patch"] = detected_patch
    meta["updatedAt"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec="seconds")
    meta["source"] = source_label
    return meta


def update_from_riot_api(meta: dict, api_key: str, platform: str, region: str, max_players: int, max_matches: int) -> dict:
    headers = {"X-Riot-Token": api_key, "User-Agent": "TFT19-MetaUpdater/1.1"}
    plat_base = f"https://{platform}.api.riotgames.com"
    reg_base = f"https://{region}.api.riotgames.com"

    # 1. Lấy danh sách Thách Đấu / Đại Cao Thủ / Cao Thủ
    entries = []
    for league in ("challenger", "grandmaster", "master"):
        try:
            data = http_get_json(f"{plat_base}/tft/league/v1/{league}", headers=headers)
            entries = data.get("entries", [])
            if entries:
                break
        except urllib.error.HTTPError as e:
            print(f"[warn] Không truy cập được {league} ({e.code}): {e.reason}")
            if e.code in (401, 403):
                raise
        time.sleep(0.2)

    if not entries:
        raise RuntimeError("Không lấy được danh sách người chơi xếp hạng từ Riot API.")

    entries.sort(key=lambda x: x.get("leaguePoints", 0), reverse=True)
    puuids = []
    for ent in entries[:max_players]:
        if ent.get("puuid"):
            puuids.append(ent["puuid"])
        elif ent.get("summonerId"):
            try:
                summ = http_get_json(f"{plat_base}/tft/summoner/v1/summoners/{ent['summonerId']}", headers=headers)
                if summ.get("puuid"):
                    puuids.append(summ["puuid"])
            except Exception:
                pass
            time.sleep(0.15)

    # 2. Thu thập danh sách trận gần nhất
    match_ids = []
    seen_matches = set()
    for puuid in puuids:
        if len(match_ids) >= max_matches:
            break
        try:
            ids = http_get_json(f"{reg_base}/tft/match/v1/matches/by-puuid/{puuid}/ids?start=0&count=5", headers=headers)
            for mid in ids:
                if mid not in seen_matches:
                    seen_matches.add(mid)
                    match_ids.append(mid)
                    if len(match_ids) >= max_matches:
                        break
        except Exception as e:
            print(f"[warn] Lỗi lấy match list: {e}")
        time.sleep(0.15)

    if not match_ids:
        raise RuntimeError("Không lấy được mã trận đấu nào từ Riot API.")

    # 3. Phân tích các bàn cờ Xếp Hạng Set 19
    boards = []
    detected_patch = None

    for mid in match_ids:
        try:
            match = http_get_json(f"{reg_base}/tft/match/v1/matches/{mid}", headers=headers)
        except Exception as e:
            print(f"[warn] Bỏ qua trận {mid}: {e}")
            time.sleep(0.2)
            continue
        time.sleep(0.15)

        info = match.get("info", {})
        is_set_19 = (info.get("tft_set_number") == 19) or ("19" in str(info.get("tft_set_core_name", "")))
        if not is_set_19:
            continue
        # Ưu tiên trận Xếp Hạng chuẩn (queue_id 1100); bỏ qua Hyper Roll / Double Up nếu khác
        qid = info.get("queue_id")
        if qid is not None and qid not in (1100, 1090):
            continue

        gv = str(info.get("game_version", ""))
        m_ver = re.search(r"(\d+\.\d+)", gv)
        if m_ver and not detected_patch:
            detected_patch = m_ver.group(1)

        for p in info.get("participants", []):
            placement = int(p.get("placement", 8))
            level = int(p.get("level", 8))
            units = set()
            for u in p.get("units", []):
                cname = map_riot_unit_name(u.get("character_id", ""))
                if cname:
                    units.add(cname)
            if len(units) < 5:
                continue
            boards.append((placement, level, units))

    if len(boards) < 24:
        raise RuntimeError(f"Chưa đủ dữ liệu Set 19 ({len(boards)} bàn cờ) để cập nhật thống kê.")

    return aggregate_boards_into_meta(
        meta,
        boards,
        source_label=f"Riot TFT API ({platform.upper()} Challenger • {len(boards)} boards)",
        detected_patch=detected_patch,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Cập nhật meta.json & meta-data.js cho TFT Mùa 19")
    parser.add_argument("--sync-js", action="store_true", help="Chỉ đồng bộ meta.json -> meta-data.js không gọi Riot API")
    parser.add_argument("--refresh-patch", action="store_true", help="Cập nhật timestamp khi sync local")
    parser.add_argument("--platform", default=os.environ.get("RIOT_PLATFORM", "kr"), help="Cụm server (kr, vn2, na1, euw1...)")
    parser.add_argument("--region", default=os.environ.get("RIOT_REGION", "asia"), help="Khu vực routing (asia, sea, americas, europe)")
    parser.add_argument("--max-players", type=int, default=15, help="Số người chơi top lấy mẫu")
    parser.add_argument("--max-matches", type=int, default=35, help="Số trận đấu lấy mẫu")
    args = parser.parse_args()

    meta = load_existing_meta()
    api_key = os.environ.get("RIOT_API_KEY", "").strip()

    if args.sync_js or not api_key:
        if not args.sync_js and not api_key:
            print("[info] Không có RIOT_API_KEY -> chạy chế độ đồng bộ meta.json -> meta-data.js.")
        if args.refresh_patch:
            meta["updatedAt"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec="seconds")
        write_meta_files(meta)
        print(f"[ok] Đã đồng bộ {META_JS_PATH.name} (Patch {meta.get('patch')} • {len(meta.get('comps', []))} bài Meta).")
        return 0

    try:
        updated = update_from_riot_api(meta, api_key, args.platform, args.region, args.max_players, args.max_matches)
        write_meta_files(updated)
        print(f"[ok] Đã cập nhật Meta tự động từ Riot API: {updated['source']} (Patch {updated['patch']}).")
        return 0
    except Exception as exc:
        print(f"[warn] Không thể cập nhật từ Riot API ({exc}) -> giữ nguyên meta.json và đồng bộ meta-data.js.")
        write_meta_files(meta)
        return 0


if __name__ == "__main__":
    sys.exit(main())
