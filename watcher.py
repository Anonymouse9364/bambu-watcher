import os
import json
import re
import requests

WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json,text/html,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://google.com",
}

def send_discord(title, items):
    if not items:
        return
    chunks = [items[i:i+15] for i in range(0, len(items), 15)]
    for idx, chunk in enumerate(chunks):
        header = f"🚨 **{title}**" if idx == 0 else f"🚨 **{title} (cont.)**"
        body = "\n".join(f"- `{item}`" for item in chunk)
        requests.post(WEBHOOK, json={"content": f"{header}\n{body}"})

def get_github_files():
    url = "https://api." + "https://github.com"
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code != 200:
        print("GitHub status:", r.status_code)
        return []
    return [
        item["path"] for item in r.json().get("tree", [])
        if item["path"].startswith("resources/profiles/BBL/")
    ]

def get_sitemap_urls():
    urls = set()
    sitemaps = [
        "https://bambulab." + "com/sitemap.xml",
        "https://store.bambulab." + "com/sitemap.xml",
    ]
    for sm in sitemaps:
        try:
            r = requests.get(sm, headers=HEADERS, timeout=15)
            found = re.findall(r"<loc>(https?://[^<]+)</loc>", r.text)
            for link in found:
                if link.endswith(".xml") and "makerworld" not in link:
                    sub = requests.get(link, headers=HEADERS, timeout=15)
                    urls.update(re.findall(r"<loc>(https?://[^<]+)</loc>", sub.text))
                elif not link.endswith(".xml"):
                    urls.add(link)
        except Exception as e:
            print("Sitemap error:", sm, e)
    return sorted(urls)

def get_fcc_filings():
    ids = set()
    sources = [
        "https://fccid." + "io/2A64J",
        "https://apps.fcc." + "gov/oetcf/eas/reports/GenericSearchResult.cfm?RequestTimeout=500&grantee_code=2A64J",
    ]
    for src in sources:
        try:
            r = requests.get(src, headers=HEADERS, timeout=20)
            ids.update(re.findall(r"2A64J-[A-Z0-9-]+", r.text))
            if ids:
                break
        except Exception as e:
            print("FCC error:", src, e)
    return sorted(ids)

def main():
    old_state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    first_run = not (old_state.get("github") and old_state.get("sitemap"))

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
