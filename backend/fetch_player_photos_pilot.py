"""
50-player Wikidata (P18) + Wikimedia Commons pilot matcher for ScoutIQ.
Strictly matches by player name, birth year (P569), nationality (P27), and
association football occupation (P106 = Q937857). Records image URL,
attribution, source page URL, and individual Creative Commons license.

Never guesses identities or modifies data/player_seasons.csv.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import html
import re
import time
import unicodedata
import urllib.parse

from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT_DIR / "data" / "player_seasons.csv"
NATIONS_META_PATH = ROOT_DIR / "data" / "metadata" / "nations_meta.json"
PLAYERS_META_PATH = ROOT_DIR / "data" / "metadata" / "players_meta.json"
PILOT_REPORT_PATH = ROOT_DIR / "data" / "metadata" / "pilot_50_report.json"

USER_AGENT = "ScoutIQ-Pilot/0.1 (educational scouting project; read-only pilot)"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# Map FIFA codes to expected Wikidata nationality labels (exact match)
EXTRA_NATIONALITY_ALIASES = {
    "ENG": ["united kingdom", "england"],
    "SCO": ["united kingdom", "scotland"],
    "WAL": ["united kingdom", "wales"],
    "NIR": ["united kingdom", "northern ireland", "ireland"],
    "NED": ["kingdom of the netherlands", "netherlands"],
    "USA": ["united states"],
    "KOR": ["south korea", "korea"],
    "CIV": ["ivory coast", "côte d'ivoire"],
    "COD": ["democratic republic of the congo", "dr congo"],
    "CGO": ["republic of the congo"],
    "CZE": ["czech republic", "czechia"],
    "TUR": ["turkey", "türkiye"],
    "MKD": ["north macedonia"],
    "BIH": ["bosnia and herzegovina"],
    "SRB": ["serbia"],
    "MNE": ["montenegro"],
    "CRO": ["croatia"],
    "SVN": ["slovenia"],
    "SVK": ["slovakia"],
    "ROU": ["romania"],
    "SUI": ["switzerland"],
    "GER": ["germany"],
    "DEN": ["denmark"],
    "POR": ["portugal"],
    "GRE": ["greece"],
    "BUL": ["bulgaria"],
    "RSA": ["south africa"],
    "ALG": ["algeria"],
    "MAR": ["morocco"],
    "TUN": ["tunisia"],
    "SEN": ["senegal"],
    "NGA": ["nigeria"],
    "GHA": ["ghana"],
    "CMR": ["cameroon"],
    "MLI": ["mali"],
    "GUI": ["guinea"],
    "GAB": ["gabon"],
    "BFA": ["burkina faso"],
    "URU": ["uruguay"],
    "ARG": ["argentina"],
    "BRA": ["brazil"],
    "COL": ["colombia"],
    "CHI": ["chile"],
    "ECU": ["ecuador"],
    "PAR": ["paraguay"],
    "PER": ["peru"],
    "VEN": ["venezuela"],
    "JPN": ["japan"],
    "CAN": ["canada"],
    "MEX": ["mexico"],
    "JAM": ["jamaica"],
    "UKR": ["ukraine"],
    "POL": ["poland"],
    "NOR": ["norway"],
    "SWE": ["sweden"],
    "FIN": ["finland"],
    "AUT": ["austria"],
    "BEL": ["belgium"],
    "ESP": ["spain"],
    "FRA": ["france"],
    "ITA": ["italy"],
    "GEO": ["georgia"],
    "HUN": ["hungary"],
    "IRL": ["ireland"],
    "ISL": ["iceland"],
    "ALB": ["albania"],
    "KVX": ["kosovo"],
}


def strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    ).lower().strip()


def http_get_json(url: str, params: dict) -> dict:
    full_url = f"{url}?{urllib.parse.urlencode(params)}"
    return json.loads(download(full_url))


def download(url):
    # curl uses the system trust store. Respect Wikimedia's Retry-After.
    with tempfile.NamedTemporaryFile() as headers:
        for _ in range(3):
            response = subprocess.run([
                "curl", "-sS", "--max-time", "30", "--max-filesize", "3000000",
                "-D", headers.name, "-A", USER_AGENT, url,
            ], capture_output=True, check=True)
            raw = Path(headers.name).read_text()
            status = re.findall(r"^HTTP/\S+ (\d+)", raw, re.M)[-1]
            if status == "429":
                delay = re.search(r"retry-after: (\d+)", raw, re.I)
                time.sleep(int(delay[1]) + 2 if delay else 65)
            elif status == "200":
                return response.stdout
            else:
                raise ValueError(f"HTTP {status}")
    raise TimeoutError("Wikimedia rate limit")


def select_pilot_players(df: pd.DataFrame) -> pd.DataFrame:
    """Pick 50 representative players (10 per league): 4 stars, 3 U21, 3 lesser-known."""
    d = df[(df["season"] == 2526) & (df["ss_minutesPlayed"] >= 630)].copy()
    d = d.sort_values("ss_minutesPlayed", ascending=False).drop_duplicates(subset=["ss_player_id"])

    selected_rows = []
    for league in sorted(d["league"].unique()):
        lg = d[d["league"] == league].copy()
        picked_ids = set()

        # 4 established stars (highest ss_rating with >=1500 min)
        stars = lg[lg["ss_minutesPlayed"] >= 1500].sort_values("ss_rating", ascending=False)
        for _, row in stars.iterrows():
            if len([r for r in selected_rows if r["league"] == league and r["tier"] == "star"]) >= 4:
                break
            item = row.to_dict()
            item["tier"] = "star"
            selected_rows.append(item)
            picked_ids.add(row["ss_player_id"])

        # 3 young prospects (age <= 21)
        u21 = lg[(lg["age"] <= 21) & (~lg["ss_player_id"].isin(picked_ids))].sort_values("ss_minutesPlayed", ascending=False)
        for _, row in u21.iloc[::max(1, len(u21) // 4)].iterrows():
            if len([r for r in selected_rows if r["league"] == league and r["tier"] == "u21"]) >= 3:
                break
            item = row.to_dict()
            item["tier"] = "u21"
            selected_rows.append(item)
            picked_ids.add(row["ss_player_id"])

        # 3 lesser-known / lower-rating regulars (bottom quartile rating, >=800 min)
        lesser = lg[(lg["ss_minutesPlayed"] >= 800) & (~lg["ss_player_id"].isin(picked_ids))].sort_values("ss_rating", ascending=True)
        for _, row in lesser.iloc[::max(1, len(lesser) // 5)].iterrows():
            if len([r for r in selected_rows if r["league"] == league and r["tier"] == "lesser_known"]) >= 3:
                break
            item = row.to_dict()
            item["tier"] = "lesser_known"
            selected_rows.append(item)
            picked_ids.add(row["ss_player_id"])

    return pd.DataFrame(selected_rows).reset_index(drop=True)


def match_wikidata_player(name: str, born_year: int, nation_code: str, nations_meta: dict) -> tuple[dict | None, str]:
    """Search Wikidata entities and verify occupation, birth year, and nationality strictly."""
    search_data = http_get_json(WIKIDATA_API, {
        "action": "wbsearchentities",
        "search": name,
        "language": "en",
        "type": "item",
        "limit": 8,
        "format": "json",
    })
    results = search_data.get("search", [])
    if "error" in search_data:
        raise ValueError("Wikidata error")
    if not results:
        return None, "no_wikidata_search_results"

    qids = [r["id"] for r in results]
    expected_nations = set(EXTRA_NATIONALITY_ALIASES.get(nation_code, []))
    meta_entry = nations_meta.get(nation_code)
    if meta_entry:
        expected_nations.add(meta_entry["name"].lower())

    sparql = f"""
SELECT ?item ?itemLabel ?dob ?image ?countryLabel ?occ WHERE {{
  VALUES ?item {{ {' '.join(f'wd:{q}' for q in qids)} }}
  ?item wdt:P106 wd:Q937857 .
  OPTIONAL {{ ?item wdt:P569 ?dob . }}
  OPTIONAL {{ ?item wdt:P18 ?image . }}
  OPTIONAL {{ ?item wdt:P27 ?country . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
"""
    sparql_data = http_get_json(WIKIDATA_SPARQL, {"query": sparql, "format": "json"})
    bindings = sparql_data.get("results", {}).get("bindings", [])
    if not bindings:
        return None, "no_footballer_entity_found"

    # Group bindings per QID
    by_qid: dict[str, dict] = {}
    for b in bindings:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        entry = by_qid.setdefault(qid, {
            "qid": qid,
            "label": b.get("itemLabel", {}).get("value", ""),
            "birth_years": set(),
            "countries": set(),
            "images": set(),
        })
        if "dob" in b:
            dob_str = b["dob"]["value"]
            if len(dob_str) >= 4 and dob_str[:4].isdigit():
                entry["birth_years"].add(int(dob_str[:4]))
        if "countryLabel" in b:
            entry["countries"].add(b["countryLabel"]["value"].lower())
        if "image" in b:
            entry["images"].add(b["image"]["value"])

    verified = []
    target_norm = strip_accents(name)
    for entry in by_qid.values():
        label_norm = strip_accents(entry["label"])
        # Require exact birth year match
        if not born_year or entry["birth_years"] != {born_year}:
            continue
        # Require name similarity (exact normalized or token overlap for mononyms / multi-part names)
        target_tokens = set(target_norm.split())
        label_tokens = set(label_norm.split())
        if label_norm != target_norm and not (target_tokens and target_tokens.issubset(label_tokens)):
            continue
        # Require nationality match when country data exists
        if expected_nations and entry["countries"]:
            country_match = any(
                exp == c
                for c in entry["countries"]
                for exp in expected_nations
            )
            if not country_match:
                continue
        else:
            # Refuse unverified missing-nationality match
            continue
        verified.append(entry)

    if len(verified) == 0:
        return None, "no_birthyear_nationality_match"
    if len(verified) > 1:
        return None, f"ambiguous_candidates:{[v['qid'] for v in verified]}"

    match = verified[0]
    if not match["images"]:
        return {"qid": match["qid"], "label": match["label"], "has_image": False}, "matched_no_commons_image"

    raw_img_url = sorted(match["images"])[0]
    # Convert Special:FilePath URL into Commons filename
    filename = urllib.parse.unquote(raw_img_url.rsplit("/", 1)[-1])
    return {
        "qid": match["qid"],
        "label": match["label"],
        "has_image": True,
        "filename": filename,
    }, "matched_with_image"


def fetch_commons_image_info(filename: str) -> dict | None:
    data = http_get_json(COMMONS_API, {
        "action": "query",
        "titles": f"File:{filename}",
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|size",
        "iiurlwidth": 220,
        "format": "json",
    })
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        infos = page.get("imageinfo")
        if not infos:
            return None
        info = infos[0]
        ext = info.get("extmetadata", {})
        return {
            "image_url": info.get("thumburl") or info.get("url"),
            "full_url": info.get("url"),
            "source_page_url": info.get("descriptionurl"),
            "license": ext.get("LicenseShortName", {}).get("value"),
            "license_url": ext.get("LicenseUrl", {}).get("value", "").replace(
                "http://creativecommons.org/", "https://creativecommons.org/"
            ).removesuffix("/deed.en"),
            "attribution": _strip_html(ext.get("Artist", {}).get("value", "")),
            "width": info.get("width"),
            "height": info.get("height"),
        }
    return None


def _strip_html(raw: str) -> str:
    cleaned = re.sub(r"<[^>]+>", "", raw or "")
    return html.unescape(" ".join(cleaned.split()))


def reusable(info):
    if not info or not info["attribution"] or not info["source_page_url"]:
        return False
    match = re.fullmatch(r"CC (BY(?:-SA)?) ([234]\.0|2\.5)", info["license"] or "")
    if match:
        expected = f"https://creativecommons.org/licenses/{match[1].lower()}/{match[2]}"
    elif info["license"] == "CC0":
        expected = "https://creativecommons.org/publicdomain/zero/1.0"
    else:
        return False
    return (info["image_url"].startswith("https://")
            and (info["license_url"] or "").rstrip("/") == expected
            and info["source_page_url"].startswith("https://commons.wikimedia.org/wiki/File:")
            and urllib.parse.urlsplit(info["image_url"]).hostname in
            {"upload.wikimedia.org", "thumb.wikimedia.org"})


def run_pilot() -> None:
    df = pd.read_csv(DATA_PATH)
    nations_meta = json.loads(NATIONS_META_PATH.read_text(encoding="utf-8"))
    pilot_df = select_pilot_players(df)
    print(f"Selected {len(pilot_df)} pilot players across {pilot_df['league'].nunique()} leagues.")

    players_meta = json.loads(PLAYERS_META_PATH.read_text(encoding="utf-8"))
    records = []
    stats = {
        "total": len(pilot_df),
        "matched_with_image": 0,
        "matched_no_commons_image": 0,
        "unmatched": 0,
        "errors": 0,
    }

    photos = ROOT_DIR / "frontend/public/photos"
    photos.mkdir(parents=True, exist_ok=True)
    def checkpoint(rows):
        for path, content in [
            (PLAYERS_META_PATH, players_meta),
            (PILOT_REPORT_PATH, {"summary": stats, "records": rows}),
        ]:
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temporary.replace(path)

    previous = {}
    if PILOT_REPORT_PATH.exists():
        previous = {r["ss_player_id"]: r for r in json.loads(PILOT_REPORT_PATH.read_text())["records"]}

    for idx, row in pilot_df.iterrows():
        pid = str(int(row["ss_player_id"]))
        name = str(row["player"])
        born = int(row["born"]) if pd.notna(row["born"]) else 0
        nation = str(row["nation"]) if pd.notna(row["nation"]) else ""
        tier = str(row["tier"])
        league = str(row["league"])
        team = str(row["team"])

        old = previous.get(pid)
        same_identity = old and (old["player"], old["born"], old["nation"]) == (name, born, nation)
        saved = players_meta["players"].get(pid)
        cached = (saved and (saved["player"], saved["born"], saved["nation"]) == (name, born, nation)
                  and (photos / Path(saved["image_url"]).name).exists())
        if (same_identity and old["status"] != "unverified_rights"
                and not old["status"].startswith("error:")
                and (old["status"] != "matched_with_image" or cached)):
            records.append(old)
            stats[old["status"] if old["status"] in stats else "unmatched"] += 1
            continue
        time.sleep(1)
        match = None
        try:
            if same_identity and old["status"] == "unverified_rights" and old["source_page_url"]:
                match = {"qid": old["wikidata_qid"], "label": old["wikidata_label"],
                         "filename": urllib.parse.unquote(old["source_page_url"].split("/File:")[-1])}
                status = "matched_with_image"
            else:
                match, status = match_wikidata_player(name, born, nation, nations_meta)
            img_info = None
            if status == "matched_with_image" and match:
                time.sleep(0.15)
                img_info = fetch_commons_image_info(match["filename"])
                if not reusable(img_info):
                    status = "unverified_rights"
                else:
                    content = download(img_info["image_url"])
                    if content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"):
                        suffix = "jpg"
                    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
                        suffix = "png"
                    else:
                        raise ValueError("Expected JPEG or PNG")
                    filename = f"{pid}.{suffix}"
                    (photos / filename).write_bytes(content)
                    img_info["image_url"] = f"/photos/{filename}"
                if not img_info:
                    status = "missing_license_metadata"
        except Exception as exc:
            img_info, status = None, f"error:{type(exc).__name__}"
            stats["errors"] += 1

        if status == "matched_with_image" and img_info:
            stats["matched_with_image"] += 1
            players_meta["players"][pid] = {
                "player": name,
                "born": born,
                "nation": nation,
                "image_url": img_info["image_url"],
                "image_source": "wikimedia_commons",
                "license": img_info["license"],
                "license_url": img_info["license_url"],
                "attribution": img_info["attribution"],
                "source_page_url": img_info["source_page_url"],
                "external_ids": {
                    "fifa_id": int(row["fifa_id"]) if pd.notna(row["fifa_id"]) else None,
                    "wikidata_qid": match["qid"],
                },
            }
        elif status == "matched_no_commons_image":
            stats["matched_no_commons_image"] += 1
        elif not status.startswith("error:"):
            stats["unmatched"] += 1

        records.append({
            "ss_player_id": pid,
            "player": name,
            "team": team,
            "league": league,
            "tier": tier,
            "born": born,
            "nation": nation,
            "status": status,
            "wikidata_qid": match["qid"] if match else None,
            "wikidata_label": match["label"] if match else None,
            "license": img_info.get("license") if img_info else None,
            "image_url": img_info.get("image_url") if img_info else None,
            "attribution": img_info.get("attribution") if img_info else None,
            "source_page_url": img_info.get("source_page_url") if img_info else None,
        })
        processed = {r["ss_player_id"] for r in records}
        checkpoint(records + [v for k, v in previous.items() if k not in processed])
        print(f"[{idx+1:2d}/{len(pilot_df)}] {tier:12s} | {name:24s} ({nation}, {born}) -> {status}")

    players_meta["_meta"]["status"] = f"Pilot complete: {stats['matched_with_image']}/{stats['total']} verified photos."
    checkpoint(records)
    print("\nSUMMARY:", json.dumps(stats, indent=2))


if __name__ == "__main__":
    run_pilot()
