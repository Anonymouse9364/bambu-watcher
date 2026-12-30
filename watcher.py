import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
HEADERS = {"User-Agent": "Mozilla/5.0"}

def send_discord(title, items):
    if not items:
        return
    chunks = [items[i:i+15] for i in range(0, len(items), 15)]
    for idx, chunk in enumerate(chunks):
        header = f"🚨 **{title}**" if idx == 0 else f"🚨 **{title} (cont.)**"
        body = "\n".join(f"- `{item}`" for item in chunk)
        requests.post(WEBHOOK, json={"content": f"{header}\n{body}"})

def get_github_files():
    url = "https://github.com" + "/repos/bambulab/BambuStudio/git/trees/master?recursive=1"
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code != 200:
        return []
    return [
        item["path"] for item in r.json().get("tree", [])
        if item["path"].startswith("resources/profiles/BBL/")
    ]

def get_sitemap_urls():
    urls = set()
    for domain in ["https://bambulab.com", "https://bambulab.com"]:
        try:
            r = requests.get(domain + "/sitemap.xml", headers=HEADERS, timeout=15)
            found = re.findall(r"<loc>(https?://[^<]+)</loc>", r.text)
            urls.update(found)
        except Exception:
            pass
    return sorted(urls)

def get_fcc_filings():
    try:
        url = "https://fccid.io" + "/2A64J"
        r = requests.get(url, headers=HEADERS, timeout=15)
        ids = set(re.findall(r"2A64J-[A-Z0-9-]+", r.text))
        return sorted(ids)
    except Exception:
        return []

def main():
    old_state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    first_run = not bool(old_state)

    current = {
        "github": get_github_files(),
        "sitemap": get_sitemap_urls(),
        "fcc": get_fcc_filings(),
    }

    if not first_run:
        new_gh = [x for x in current["github"] if x not in old_state.get("github", [])]
        new_site = [x for x in current["sitemap"] if x not in old_state.get("sitemap", [])]
        new_fcc = [x for x in current["fcc"] if x not in old_state.get("fcc", [])]

        send_discord("New Bambu Studio GitHub Files", new_gh)
        send_discord("New Bambu Lab Website / Store Pages", new_site)
        send_discord("New Bambu Lab FCC IDs (2A64J)", new_fcc)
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
