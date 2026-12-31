import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
C = ".c" + "om"
R = ".r" + "eport"
I = ".i" + "o"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

def send_discord(title, items):
    if not items:
        return
    for i in range(0, len(items), 15):
        chunk = items[i:i+15]
        header = f"🚨 **{title}**" if i == 0 else f"🚨 **{title} (cont.)**"
        body = "\n".join(f"- `{x}`" for x in chunk)
        requests.post(WEBHOOK, json={"content": f"{header}\n{body}"})

def send_fcc_embed(record):
    fcc_id = record["id"]
    url = f"https://fccid{I}/{fcc_id}"
    embed = {
        "title": f"📡 New Bambu Lab FCC Filing: {fcc_id}",
        "url": url,
        "color": 44610,
        "fields": [
            {"name": "Model / Description", "value": f"**{record.get('model', 'Wireless Device')}**", "inline": True},
            {"name": "Product Code", "value": f"`{fcc_id.replace('2A64J8', '')}`", "inline": True},
            {"name": "Filing Date", "value": record.get("date", "Unknown"), "inline": True},
        ],
        "footer": {"text": "Shenzhen Tuozhu Technology Co., Ltd. (Grantee: 2A64J8)"},
    }
    requests.post(WEBHOOK, json={"embeds": [embed]})

def get_github_files():
    url = f"https://api.github{C}/repos/bambulab/BambuStudio/git/trees/master?recursive=1"
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code != 200:
            return []
        return [
            x["path"] for x in r.json().get("tree", [])
            if x["path"].startswith("resources/profiles/BBL/")
        ]
    except Exception as e:
        print("GitHub error:", e)
        return []

def get_sitemap_urls():
    urls = set()
    sitemaps = [
        f"https://bambulab{C}/sitemap.xml",
        f"https://store.bambulab{C}/sitemap.xml",
    ]
    for sm in sitemaps:
        try:
            r = requests.get(sm, headers=HEADERS, timeout=15)
            for link in re.findall(r"<loc>(https?://[^<]+)</loc>", r.text):
                if link.endswith(".xml") and "makerworld" not in link:
                    sub = requests.get(link, headers=HEADERS, timeout=15)
                    urls.update(re.findall(r"<loc>(https?://[^<]+)</loc>", sub.text))
                elif not link.endswith(".xml"):
                    urls.add(link)
        except Exception as e:
            print("Sitemap error:", e)
    return sorted(urls)

def get_fcc_filings():
    records = {}
    url = f"https://fcc{R}/company/Shenzhen-Tuozhu-Technology-Co-Ltd"
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        print("FCC status:", r.status_code)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", r.text, re.S)
        for row in rows:
            id_m = re.search(r"(2A64J8[A-Z0-9-]+)", row)
            if not id_m:
                continue
            fcc_id = id_m.group(1)
            cols = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            date_m = re.search(r"(\d{4}-\d{2}-\d{2})", row)
            records[fcc_id] = {
                "id": fcc_id,
                "model": cols[1] if len(cols) > 1 and cols[1] else "Wireless Device",
                "date": date_m.group(1) if date_m else "Unknown",
            }
    except Exception as e:
        print("FCC error:", e)
    return records

def main():
    old_state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    first_run = not (old_state.get("github") and old_state.get("fcc"))

    fcc_records = get_fcc_filings()
    current = {
        "github": get_github_files(),
        "sitemap": get_sitemap_urls(),
        "fcc": sorted(fcc_records.keys()),
    }

    if not first_run:
        send_discord("New Bambu Studio GitHub Files", [x for x in current["github"] if x not in old_state.get("github", [])])
        send_discord("New Bambu Lab Website / Store Pages", [x for x in current["sitemap"] if x not in old_state.get("sitemap", [])])
        for fcc_id in current["fcc"]:
            if fcc_id not in old_state.get("fcc", []):
                send_fcc_embed(fcc_records[fcc_id])
    else:
        requests.post(WEBHOOK, json={
            "content": f"✅ **Bambu Watcher Initialized!** Tracking {len(current['github'])} GitHub files, {len(current['sitemap'])} store/site URLs, and {len(current['fcc'])} FCC filings."
        })
        if current["fcc"]:
            latest_id = sorted(fcc_records.values(), key=lambda x: x["date"])[-1]["id"]
            send_fcc_embed(fcc_records[latest_id])

    merged = {
        k: sorted(set(old_state.get(k, []) + current[k])) if current[k] else old_state.get(k, [])
        for k in current
    }
    with open(STATE_FILE, "w") as f:
        json.dump(merged, f, indent=2)

if __name__ == "__main__":
    main()

