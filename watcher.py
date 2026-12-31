import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
C = ".c" + "om"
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

def send_fcc_embed(fcc_id):
    url = f"https://fccid{I}/{fcc_id}"
    product_name = "Unknown Model"
    filing_date = "Unknown"
    freqs = "Unknown"
    docs = "Unknown"
    try:
        html = requests.get(url, headers=HEADERS, timeout=15).text
        title_m = re.search(r"<h1[^>]*>.*?</h1>\s*<p[^>]*>([^<]+)</p>", html, re.S)
        if title_m:
            product_name = title_m.group(1).strip()
        date_m = re.search(r"Latest Filing.*?(\d{4}-\d{2}-\d{2})", html, re.S)
        if date_m:
            filing_date = date_m.group(1)
        freq_m = re.search(r"Frequencies.*?<td[^>]*>(.*?)</td>", html, re.S)
        if freq_m:
            freqs = re.sub(r"<[^>]+>", " ", freq_m.group(1)).strip()
            freqs = re.sub(r"\s+", " ", freqs)
        doc_m = re.search(r"Matched Documents.*?<td[^>]*>\s*(\d+)", html, re.S)
        if doc_m:
            docs = doc_m.group(1)
    except Exception as e:
        print("FCC detail error:", e)

    embed = {
        "title": f"📡 New Bambu Lab FCC Filing: {fcc_id}",
        "url": url,
        "color": 44610,
        "fields": [
            {"name": "Model / Product Name", "value": f"**{product_name}**", "inline": True},
            {"name": "Product Code", "value": f"`{fcc_id.replace('2A64J8', '')}`", "inline": True},
            {"name": "Latest Filing", "value": filing_date, "inline": True},
            {"name": "Frequencies", "value": freqs[:100] or "N/A", "inline": True},
            {"name": "Matched Documents", "value": docs, "inline": True},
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
    ids = set()
    try:
        r = requests.get(f"https://fccid{I}/2A64J8", headers=HEADERS, timeout=15)
        ids.update(re.findall(r"2A64J8[A-Z0-9-]+", r.text))
    except Exception as e:
        print("FCC error:", e)
    return sorted(ids)

def main():
    old_state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    first_run = not (old_state.get("github") and old_state.get("fcc"))

    current = {
        "github": get_github_files(),
        "sitemap": get_sitemap_urls(),
        "fcc": get_fcc_filings(),
    }

    if not first_run:
        send_discord("New Bambu Studio GitHub Files", [x for x in current["github"] if x not in old_state.get("github", [])])
        send_discord("New Bambu Lab Website / Store Pages", [x for x in current["sitemap"] if x not in old_state.get("sitemap", [])])
        for fcc_id in current["fcc"]:
            if fcc_id not in old_state.get("fcc", []):
                send_fcc_embed(fcc_id)
    else:
        requests.post(WEBHOOK, json={
            "content": f"✅ **Bambu Watcher Initialized!** Tracking {len(current['github'])} GitHub files, {len(current['sitemap'])} store/site URLs, and {len(current['fcc'])} FCC filings."
        })
        if current["fcc"]:
            send_fcc_embed(current["fcc"][-1])

    merged = {
        k: sorted(set(old_state.get(k, []) + current[k])) if current[k] else old_state.get(k, [])
        for k in current
    }
    with open(STATE_FILE, "w") as f:
        json.dump(merged, f, indent=2)

if __name__ == "__main__":
    main()
