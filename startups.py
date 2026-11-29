"""Weekly: check VC portfolio pages, alert on startups not seen before, keep startups.md as the full list."""
import json
import re
import sys
import time
import urllib.parse
from html import unescape

from jobs import ROOT, Links, get, notify

SEEN = ROOT / "seen_startups.json"
# links that are never a portfolio startup: social, press, site builders, forms
SKIP = """linkedin.com facebook.com twitter.com x.com instagram.com youtube.com tiktok.com t.me wa.me whatsapp.com
github.com medium.com substack.com vimeo.com apple.com google.com bing.com wikipedia.org microsoft.com
webflow.com wix.com wordpress.org elementor.com godaddy.com framer.com tinyurl.com tally.so forms.monday.com
meetup.com airtable.com hiringplatform.com base44.app cookiedatabase.org
globes.co.il calcalistech.com themarker.com mako.co.il jpost.com israelhayom.com techtime.co.il techtime.news
jns.org ynet.co.il timesofisrael.com geektime.co.il crn.com ft.com insideradio.com insurtechinsights.com""".split()


def host(url):
    h = urllib.parse.urlparse(url.strip()).netloc.lower().split(":")[0].strip()
    return h[4:] if h.startswith("www.") else h


def skipped(h, own):
    return h == own or h.endswith("." + own) or any(h == s or h.endswith("." + s) for s in SKIP)


def portfolio(vc, html):
    """[(key, name, link)] for one fund. key = what identifies the startup across funds and weeks."""
    url = vc["url"]
    if "name_regex" in vc:  # logos only, no links (Kinetica): regex group 1 = startup name
        names = {unescape(" ".join(n.split())) for n in re.findall(vc["name_regex"], html)}
        return [(f"{host(url)}#{n}", n, url) for n in sorted(names)]
    p = Links()
    p.feed(html)
    out = {}
    for _, href in p.links:
        link = urllib.parse.urljoin(url, href)
        h, path = host(link), urllib.parse.urlparse(link).path
        if not link.startswith("http"):
            continue
        if "path" in vc:  # fund's own page per startup (Aurelius: /portfolio/<slug>)
            slug = path.removeprefix(vc["path"]).strip("/")
            if h == host(url) and path.startswith(vc["path"]) and slug:
                out.setdefault(f"{h}{vc['path']}{slug}", (slug.replace("-", " ").title(), link))
        elif not skipped(h, host(url)):
            out.setdefault(h, (h, f"https://{h}"))
    return [(k, n, l) for k, (n, l) in sorted(out.items())]


def main():
    vcs = json.loads((ROOT / "vcs.json").read_text("utf-8"))
    first_run = not SEEN.exists()
    seen = set() if first_run else set(json.loads(SEEN.read_text("utf-8")))
    new, failed, rows = [], [], []

    for vc in vcs:
        try:
            html = get(vc["url"])
            found = portfolio(vc, html)
            if not found:  # ponytail: one retry; Kinetica + HiCenter once served CI an empty page, fine a minute later
                time.sleep(30)
                html = get(vc["url"])
                found = portfolio(vc, html)
            if not found:  # title + size tell a bot wall from a redesign
                title = re.search(r"<title[^>]*>([^<]*)", html)
                raise ValueError(f"0 startups found ({len(html)} bytes, title {title and title.group(1).strip()!r})")
        except Exception as e:
            print(f"!! {vc['name']}: {e}", file=sys.stderr)
            failed.append(vc["name"])
            continue
        print(f"{vc['name']}: {len(found)} startups")
        for key, name, link in found:
            rows.append(f"| {vc['name']} | {name} | {link} |")
            if key not in seen:
                new.append(f"New at {vc['name']}: {name}\n{link}")
                seen.add(key)

    print(f"{len(new)} new startups")
    if first_run:
        print("first run: recorded current startups as the baseline, no alerts sent")
    elif new:
        notify(new)
    else:
        notify([f"Checked {len(vcs) - len(failed)} funds, no new startups this week."])
    SEEN.write_text(json.dumps(sorted(seen), indent=1, ensure_ascii=False), "utf-8")
    if rows:  # full current list for outreach; a failed fund's rows drop out until it loads again
        (ROOT / "startups.md").write_text(
            "# Startups in tracked VC portfolios\n\nRewritten by the weekly check.\n\n| Fund | Startup | Link |\n|---|---|---|\n"
            + "\n".join(rows) + "\n", "utf-8")
    if failed:
        sys.exit(f"failed funds: {', '.join(failed)}")


if __name__ == "__main__":
    main()
