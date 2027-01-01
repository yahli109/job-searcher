from jobs import Links, ats, comeet_jobs, matches

p = Links()
p.feed('<a href="/j/1"> Senior <b>Backend</b>\n Engineer </a><a href="/x"></a><a>no href</a>')
assert p.links == [("Senior Backend Engineer", "/j/1"), ("", "/x")], p.links

hosted = 'x COMPANY_POSITIONS_DATA = [{"name": "Buyer", "url_comeet_hosted_page": "https://c/b", "note": "a];b"}];\nmore'
assert comeet_jobs(hosted) == [("Buyer", "https://c/b")]
assert comeet_jobs("<html>no comeet here</html>") is None
# widget pages: uid/token found as "comeet_uid"/"comeet_token" (the API call itself is checked by the live run)
import jobs
calls = []
jobs.get = lambda url: calls.append(url) or '[{"name": "C++ Developer", "url_comeet_hosted_page": "https://c/1"}]'
assert comeet_jobs('var comeetvar={"comeet_token":"' + "A" * 20 + '","comeet_uid":"88.002"}') == [("C++ Developer", "https://c/1")]
assert calls[0].endswith("company/88.002/positions?token=" + "A" * 20), calls
assert comeet_jobs('"company-uid": "44.000", "token":   "' + "4" * 30 + '"') == [("C++ Developer", "https://c/1")]  # Percepto spacing

jobs.get = lambda url: '[{"title": "Systems Architect"}, {"title": "Systems Architect"}]'
assert jobs.fetch_jobs({"url": "https://x/Hiring", "json_url": "https://api/x"}) == [("Systems Architect", "https://x/Hiring#Systems%20Architect")]

# a Comeet company whose list is not found fails instead of reading every link (Percepto 2026-12-31)
jobs.get = lambda url: '<a href="/about">About</a>'
for c in ({"url": "https://x/careers", "comeet": True}, {"url": "https://www.comeet.com/jobs/x/1A.001"}):
    try:
        jobs.fetch_jobs(c)
    except ValueError:
        continue
    assert False, c
assert jobs.fetch_jobs({"url": "https://x/careers"}) == [("About", "https://x/about")]  # other pages still read links

jobs.get = lambda url: calls.append(url) or '{"name": "Shifters", "jobs": [{"title": "AI Engineer", "url": "https://apply.workable.com/j/AB12"}]}'
assert jobs.fetch_jobs({"url": "https://apply.workable.com/shifters-ai/"}) == [("AI Engineer", "https://apply.workable.com/j/AB12")]
assert calls[-1] == "https://apply.workable.com/api/v1/widget/accounts/shifters-ai", calls
jobs.get = {"https://x/careers": '<script src="/assets/index-Ab_1.js"></script>', "https://x/assets/index-Ab_1.js": '{title:"Chemist, R&D",slug:"c"}'}.get
assert jobs.fetch_jobs({"url": "https://x/careers", "bundle": True, "title_regex": '{title:"([^"]+)"'}) == [("Chemist, R&D", "https://x/careers#Chemist%2C%20R%26D")]
assert matches("Senior Backend Engineer", ["engineer"])
assert not matches("Sales Lead", ["engineer"])
assert matches("Sales Lead", [])

assert ats("https://boards.greenhouse.io/anthropic") == ("greenhouse", "anthropic")
assert ats("https://job-boards.greenhouse.io/anthropic/jobs/123") == ("greenhouse", "anthropic")
assert ats("https://jobs.lever.co/palantir") == ("lever", "palantir")
assert ats("https://jobs.ashbyhq.com/notion") == ("ashby", "notion")
assert ats("https://apply.workable.com/shifters-ai/") == ("workable", "shifters-ai")
assert ats("https://www.wix.com/jobs") == ("html", None)

# failure streak: counted per day, reset on success, red at RED_AFTER_DAYS
f = {}
assert jobs.update_failures(f, ["A"], ["B"], "d1") == [] and f["A"]["days"] == 1
assert jobs.update_failures(f, ["A"], [], "d1") == [] and f["A"]["days"] == 1  # backup run, same day
jobs.update_failures(f, ["A"], [], "d2")
assert jobs.update_failures(f, ["A"], [], "d3") == ["A"]
assert jobs.update_failures(f, [], ["A"], "d4") == [] and f == {}
# retry: once on timeout, never on 4xx
import urllib.error
jobs.time.sleep = lambda s: None
tries = []
def flaky(c):
    tries.append(1)
    if len(tries) == 1:
        raise TimeoutError("timed out")
    return [("Job", "u")]
jobs.fetch_jobs = flaky
assert jobs.fetch_with_retry({}) == [("Job", "u")] and len(tries) == 2
tries.clear()
def limited(c):
    tries.append(1)
    raise urllib.error.HTTPError("u", 429, "Too Many Requests", None, None)
jobs.fetch_jobs = limited
try:
    jobs.fetch_with_retry({}); assert False
except urllib.error.HTTPError:
    assert len(tries) == 1

from startups import portfolio
page = ('<a href="https://www.lychee.so/">x</a><a href="https://lychee.so/about">y</a><a href="https://www.linkedin.com/c">in</a>'
        '<a href="https://en.globes.co.il/a">news</a><a href="https://blog.fund.vc/p">blog</a><a href="/team">team</a>'
        '<a href=" https://audiseai.com  ">z</a>')
assert portfolio({"url": "https://www.fund.vc/portfolio"}, page) == [
    ("audiseai.com", "audiseai.com", "https://audiseai.com"), ("lychee.so", "lychee.so", "https://lychee.so")]
own = '<a href="/portfolio/outpost-space">View</a><a href="/portfolio">all</a><a href="https://x.ai">x</a>'
assert portfolio({"url": "https://aureliuscap.co/portfolio", "path": "/portfolio/"}, own) == [
    ("aureliuscap.co/portfolio/outpost-space", "Outpost Space", "https://aureliuscap.co/portfolio/outpost-space")]
logos = '<noscript><img alt="LINE5"></noscript><img class="custom-logo" alt="KINETICA">'
assert [n for _, n, _ in portfolio({"url": "https://k.com/", "name_regex": 'alt="([^"]+)"\\s*></noscript>'}, logos)] == ["LINE5"]
print("ok")
