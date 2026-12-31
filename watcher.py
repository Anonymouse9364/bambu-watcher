import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
C = ".c" + "om"
G = ".g" + "ov"
I = ".i" + "o"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json,text/html,application/xml;q=0.9,*/*;q=0.8",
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
            {"name": "Model / Equipment", "value": f"**{record.get('model', 'Unknown')}**", "inline": True},
            {"name": "Product Code", "value": f"`{fcc_id.replace('2A64J8', '')}`", "inline": True},
            {"name": "Grant / Filing Date", "value": record.get("date", "Unknown"), "inline": True},
            {"name": "Frequencies (MHz)", "value": record.get("freqs", "N/A"), "inline": True},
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
    api = f"https://opendata.fcc{G}/resource/3b3k-3422.json?grantee_code=2A64J8&$limit=100"
    try:
        r = requests.get(api, headers=HEADERS, timeout=20)
        if r.status_code == 200:
            for row in r.json():
                prod = row.get("product_code", "").strip()
                if not prod:
                    continue
                fcc_id = f"2A64J8{prod}"
                low = row.get("lower_frequency_mhz", "")
                high = row.get("upper_frequency_mhz", "")
                freq_str = f"{low}-{high} MHz" if low and high else "N/A"
                if fcc_id not in records:
                    records[fcc_id] = {
                        "id": fcc_id,
                        "model": row.get("equipment_description") or row.get("marketing_name") or "Wireless Device",
                        "date": (row.get("grant_date") or row.get("receipt_date") or "Unknown")[:10],
                        "freqs": freq_str,
                    }
                elif freq_str != "N/A" and freq_str not in records[fcc_id]["freqs"]:
                    records[fcc_id]["freqs"] += f", {freq_str}"
    except Exception as e:
        print("FCC API error:", e)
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

