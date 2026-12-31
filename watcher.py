import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
C = ".c" + "om"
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

def get_github_files():
    url = f"https://api.github{C}/repos/bambulab/BambuStudio/git/trees/master?recursive=1"
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code != 200:
            print("GitHub status:", r.status_code)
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
        r = requests.get("https://fccid.io", headers=HEADERS, timeout=15)
        ids.update(re.findall(r"2A64J-[A-Z0-9-]+", r.text))
    except Exception as e:
        print("FCC error:", e)
    return sorted(ids)

def main():
    old_state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    first_run = not any(old_state.values())

    current = {
        "github": get_github_files(),
        "sitemap": get_sitemap_urls(),
        "fcc": get_fcc_filings(),
    }

    if not first_run:
        send_discord("New Bambu Studio GitHub Files", [x for x in current["github"] if x not in old_state.get("github", [])])
        send_discord("New Bambu Lab Website / Store Pages", [x for x in current["sitemap"] if x not in old_state.get("sitemap", [])])
        send_discord("New Bambu Lab FCC IDs (2A64J)", [x for x in current["fcc"] if x not in old_state.get("fcc", [])])
    else:
        requests.post(WEBHOOK, json={
            "content": f"✅ **Bambu Watcher Initialized!** Tracking {len(current['github'])} GitHub files, {len(current['sitemap'])} store/site URLs, and {len(current['fcc'])} FCC filings."
        })

    merged = {
        k: sorted(set(old_state.get(k, []) + current[k])) if current[k] else old_state.get(k, [])
        for k in current
    }
    with open(STATE_FILE, "w") as f:
        json.dump(merged, f, indent=2)

if __name__ == "__main__":
    main()
