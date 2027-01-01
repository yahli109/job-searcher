"""Check company career pages, filter by keywords, alert on jobs not seen before."""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent
SEEN = ROOT / "seen.json"
STATE = ROOT / "state.json"  # {"failures": {company: {"days": n, "last": date}}, "quiet_sent": date}
RED_AFTER_DAYS = 3  # a company failing this many days in a row turns the run red (GitHub emails you)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (job-searcher)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


class Links(HTMLParser):
    """Collects (text, href) for every <a> on a page."""

    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            if self._href:
                self.links.append((" ".join("".join(self._text).split()), self._href))
            self._href = None


def comeet_jobs(html):
    """Jobs from a Comeet-powered page, or None if the page isn't Comeet."""
    i = html.find("COMPANY_POSITIONS_DATA = ")  # comeet.com hosted page embeds the list
    if i >= 0:
        positions = json.JSONDecoder().raw_decode(html, i + len("COMPANY_POSITIONS_DATA = "))[0]
    else:  # company site with the Comeet widget: its public uid + token are in the page
        m = re.search(r"company/([0-9A-F]{2}\.[0-9A-F]{3})/positions\?token=([0-9A-F]+)", html)
        if m:
            uid, token = m.groups()
        else:
            u = re.search(r'uid":\s*"([0-9A-F]{2}\.[0-9A-F]{3})"', html)  # "comeet_uid" / "uid" / "company-uid"
            t = re.search(r'token":\s*"([0-9A-F]{20,})"', html)
            if not (u and t):
                return None
            uid, token = u.group(1), t.group(1)
        positions = json.loads(get(f"https://www.comeet.co/careers-api/2.0/company/{uid}/positions?token={token}"))
    return [(p["name"], p.get("url_comeet_hosted_page") or p["url_active_page"]) for p in positions]


def ats(url):
    """('greenhouse'|'lever'|'ashby'|'workable', slug) for a hosted job-board link, else ('html', None)."""
    u = urllib.parse.urlparse(url)
    slug = u.path.strip("/").split("/")[0]
    for host, kind in (("greenhouse.io", "greenhouse"), ("lever.co", "lever"), ("ashbyhq.com", "ashby"),
                       ("apply.workable.com", "workable")):
        if u.netloc.endswith(host) and slug:
            return kind, slug
    return "html", None


def fetch_jobs(c):
    """Return [(title, job_url)] for one company entry from config.json."""
    url = c["url"]
    kind, slug = ats(url)
    if kind == "greenhouse":
        data = json.loads(get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"))
        return [(j["title"], j["absolute_url"]) for j in data["jobs"]]
    if kind == "lever":
        data = json.loads(get(f"https://api.lever.co/v0/postings/{slug}?mode=json"))
        return [(j["text"], j["hostedUrl"]) for j in data]
    if kind == "ashby":
        data = json.loads(get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}"))
        return [(j["title"], j["jobUrl"]) for j in data["jobs"]]
    if kind == "workable":
        data = json.loads(get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}"))
        return [(j["title"], j["url"]) for j in data["jobs"]]
    if "json_url" in c:  # app page whose jobs come from a JSON list of {"title": ...} (Line5 on Base44)
        titles = {j["title"] for j in json.loads(get(c["json_url"]))}
        return [(t, f"{url}#{urllib.parse.quote(t)}") for t in sorted(titles)]
    html = get(url)
    jobs = comeet_jobs(html)
    if jobs is not None:
        return jobs
    if c.get("comeet") or "comeet.com/jobs/" in url:  # never fall back to every link (Percepto sent 46 site links, 2026-12-31)
        raise ValueError("Comeet job list not found on the page")
    if c.get("bundle"):  # jobs hard-coded in the app's own script, whose file name changes on every deploy (Nebula on Base44)
        html = get(urllib.parse.urljoin(url, re.search(r'src="(/assets/index-[^"]+\.js)"', html).group(1)))
    if "title_regex" in c:  # page whose jobs aren't links: regex group 1 = job title
        titles = {unescape(" ".join(t.split())) for t in re.findall(c["title_regex"], html)}
        return [(t, f"{url}#{urllib.parse.quote(t)}") for t in sorted(titles)]
    # ponytail: any other page = every link on it; JS-rendered pages return nothing, add a headless browser if one matters
    p = Links()
    p.feed(html)
    return [(t, urllib.parse.urljoin(url, h)) for t, h in p.links if t]


def fetch_with_retry(c):
    """One retry after a timeout / 5xx / network error; never after 4xx (Wix answers 429 when hit again)."""
    try:
        return fetch_jobs(c)
    except urllib.error.HTTPError as e:
        if e.code < 500:
            raise
    except Exception:  # timeouts, resets (Insignito timed out 2026-12-04)
        pass
    time.sleep(5)
    return fetch_jobs(c)


def update_failures(failures, failed, ok, today):
    """Count consecutive failing days per company; return companies at RED_AFTER_DAYS or more."""
    for name in ok:
        failures.pop(name, None)
    for name in failed:
        f = failures.setdefault(name, {"days": 0, "last": None})
        if f["last"] != today:  # two runs on one day (backup cron) count as one day
            f["days"], f["last"] = f["days"] + 1, today
    return [n for n in failed if failures[n]["days"] >= RED_AFTER_DAYS]


def failure_note(failed, failures):
    if not failed:
        return []
    names = ", ".join(f"{n} (day {failures[n]['days']})" for n in failed)
    return [f"⚠️ Could not check: {names}. The run turns red after {RED_AFTER_DAYS} days in a row."]


def matches(title, keywords):
    """No keywords = every role matches."""
    t = title.lower()
    return not keywords or any(k in t for k in keywords)


def notify(lines):
    """One Telegram message per job."""
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        if os.environ.get("GITHUB_ACTIONS"):
            sys.exit("TELEGRAM_TOKEN / TELEGRAM_CHAT_ID secrets are missing")
        print("\n\n".join(lines))  # local dry run
        return
    for text in lines:
        data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)
        time.sleep(1.1)  # Telegram allows ~1 message/sec per chat


def main():
    cfg = json.loads((ROOT / "config.json").read_text("utf-8"))
    keywords = [k.lower() for k in cfg["keywords"]]
    first_run = not SEEN.exists()
    seen = set() if first_run else set(json.loads(SEEN.read_text("utf-8")))
    state = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {}
    failures = state.setdefault("failures", {})
    today = time.strftime("%Y-%m-%d", time.gmtime())
    new, failed, ok = [], [], []

    for c in cfg["companies"]:
        try:
            jobs = fetch_with_retry(c)
        except Exception as e:
            print(f"!! {c['name']}: {e}", file=sys.stderr)
            failed.append(c["name"])
            continue
        ok.append(c["name"])
        print(f"{c['name']}: {len(jobs)} jobs")
        for title, url in jobs:
            if url not in seen and matches(title, keywords):
                new.append(f"{c['name']}: {title}\n{url}")
                seen.add(url)

    print(f"{len(new)} new matching jobs")
    red = update_failures(failures, failed, ok, today)
    if first_run:
        print("first run: recorded current jobs as the baseline, no alerts sent")
    elif new:
        notify(new + failure_note(failed, failures))  # raises on failure, so seen.json is only saved after a successful alert
    elif state.get("quiet_sent") != today:  # once a day: the backup run stays silent if the first one already reported
        notify([f"Checked {len(ok)} companies, no new jobs today."] + failure_note(failed, failures))
        state["quiet_sent"] = today
    SEEN.write_text(json.dumps(sorted(seen), indent=1, ensure_ascii=False), "utf-8")
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False, sort_keys=True), "utf-8")
    if failed:
        print(f"failed companies: {', '.join(failed)}", file=sys.stderr)
    if red:  # red run = GitHub emails you; a one-day blip only shows in the Telegram message
        sys.exit(f"failing {RED_AFTER_DAYS}+ days in a row: {', '.join(red)}")


if __name__ == "__main__":
    main()
