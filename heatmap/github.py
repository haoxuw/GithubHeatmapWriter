"""Public activity and the only permitted repository identity."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import os
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import re

NAME = "GithubHeatmapWriter"
OWNER = "haoxuw"
USER_ID = 5657197
REPO_ID = 1518858421
FULL = f"{OWNER}/{NAME}"
URL = f"https://github.com/{FULL}"
EMAIL = f"{USER_ID}+{OWNER}@users.noreply.github.com"
ORIGINAL = USER_ID


def activate(user):
    """Per-process binding for independent installs. Never adopt by name."""
    global OWNER, USER_ID, REPO_ID, FULL, URL, EMAIL
    uid, login = user["id"], user["login"]
    if uid == USER_ID:
        return
    if USER_ID != ORIGINAL or uid == ORIGINAL:
        raise RuntimeError("Active account changed. Restart the command.")
    pin = Path.home()/".github-heatmap-writer"/f"{int(uid)}.json"
    if not pin.exists():
        return
    record = json.loads(pin.read_text(encoding="utf-8"))
    if record["login"] != login or record["id"] != uid or record["repo"] == REPO_ID:
        raise RuntimeError("Invalid canvas receipt.")
    OWNER, USER_ID, REPO_ID = login, uid, int(record["repo"])
    FULL = f"{OWNER}/{NAME}"
    URL = f"https://github.com/{FULL}"
    EMAIL = f"{USER_ID}+{OWNER}@users.noreply.github.com"


def initialize():
    """Other users can only provision a brand-new public canvas for themselves."""
    user = read("user")
    uid, login = user["id"], user["login"]
    if uid == ORIGINAL or user["type"] != "User" or not re.fullmatch("[A-Za-z0-9-]+", login):
        raise RuntimeError("Original installation already pinned or unsupported account.")
    pin = Path.home()/".github-heatmap-writer"/f"{int(uid)}.json"
    pin.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if pin.exists():
        raise RuntimeError("Already initialized. No existing repository can be adopted.")
    with TemporaryDirectory() as folder:
        # Creation must succeed. Never recover from a conflict by adopting the existing name.
        repo = json.loads(run(["gh","api","--hostname","github.com","user/repos","--input","-"],
                              folder, json.dumps(dict(name=NAME, private=False, auto_init=False,
                              description="Calendar art with synthetic backdated commits")).encode()))
        if (repo["owner"]["id"] != uid or repo["full_name"] != f"{login}/{NAME}"
                or repo["visibility"] != "public" or repo["fork"] or repo["size"]):
            raise RuntimeError("Unexpected repository returned. Stopped.")
        with pin.open("x", encoding="utf-8") as handle:
            json.dump(dict(id=uid,login=login,repo=repo["id"]),handle)
        activate(user)
        from .history import git
        git(folder,"init","--template=","-b","main")
        git(folder,"-c",f"user.name={OWNER}","-c",f"user.email={EMAIL}",
            "commit","--allow-empty","-m","Initialize public contribution artwork")
        if git(folder,"ls-remote",URL+".git"):
            raise RuntimeError("Unexpected existing refs. Stopped.")
        validate(user, repo, creating=True)
        validate(read("user"), read(f"repositories/{REPO_ID}"), creating=True)
        git(folder,"push","--force-with-lease=refs/heads/main:",URL+".git","HEAD:refs/heads/main")
        guard()
        print(f"Created {URL}. Keep the ID receipt at {pin}.")


def run(args, cwd, data=b""):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_TERMINAL_PROMPT="0", GH_HOST="github.com", GH_PROMPT_DISABLED="1",
               GH_NO_UPDATE_NOTIFIER="1")
    p = subprocess.run(args, input=data, cwd=cwd, env=env, capture_output=True, timeout=120)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace").strip() or "Command failed")
    return p.stdout.decode("utf-8").strip()


def read(endpoint, query=None):
    with TemporaryDirectory() as tmp:
        args = ["gh", "api", "--hostname", "github.com", endpoint]
        if query:
            args.extend(["--input", "-"])
        result = json.loads(run(args, tmp, json.dumps(query).encode() if query else b""))
        if result.get("errors"):
            raise RuntimeError("Incomplete response from GitHub")
        return result


def validate(user, repo, creating=False):
    if (user["id"], user["login"]) != (USER_ID, OWNER):
        raise RuntimeError("Publishing is restricted to the original owner.")
    if (repo["id"] != REPO_ID or repo["owner"]["id"] != USER_ID or
            repo["owner"]["type"] != "User" or repo["full_name"] != FULL or
            repo["private"] or repo["visibility"] != "public" or repo["fork"] or
            repo["archived"] or repo["disabled"] or (not creating and repo["default_branch"] != "main") or
            repo["clone_url"] != URL + ".git"):
        raise RuntimeError("Pinned public repository identity or branch changed.")


def guard():
    user = read("user")
    validate(user, read(f"repositories/{REPO_ID}"))


def period(year, joined):
    if type(year) is not int:
        raise TypeError("Year must be an integer.")
    today = datetime.now(timezone.utc).date()
    if not joined.year <= year <= today.year:
        raise ValueError(f"Select a year from {joined.year} through {today.year}.")
    first = max(joined, date(year, 1, 1))
    last = min(today - timedelta(days=1), date(year, 12, 31))
    if last < first:
        raise ValueError("No complete days available.")
    return first, last


KINDS = {"commit": "Commit", "issue": "Issue", "pullRequest": "PullRequest",
         "pullRequestReview": "PullRequestReview"}


def fetch(first, last):
    groups = []
    for key, kind in KINDS.items():
        extra = "commitCount" if key == "commit" else ""
        groups.append(f"""
        total{kind}Contributions
        {key}ContributionsByRepository(maxRepositories:100) {{
          repository {{ visibility databaseId }}
          contributions(first:100) {{ totalCount nodes {{ occurredAt {extra} }} }}
        }}""")
    query = """
    query($from:DateTime!,$to:DateTime!) {
      viewer { databaseId contributionsCollection(from:$from,to:$to) {
        restrictedContributionsCount
        contributionCalendar {totalContributions weeks{contributionDays{date contributionCount}}}
        totalRepositoryContributions
        repositoryContributions(first:100){nodes{occurredAt repository{visibility}}}
        """ + " ".join(groups) + """
      } }
    }"""
    result = read("graphql", {"query": query, "variables": {
        "from": f"{first}T00:00:00Z", "to": f"{last}T23:59:59Z"}})
    return result["data"]["viewer"]


def public_days(first, last, uid):
    """Split truncated connections. Ignore all private and restricted records."""
    data = fetch(first, last)
    if data["databaseId"] != uid:
        raise RuntimeError("GitHub identity changed.")
    c = data["contributionsCollection"]
    days, own = Counter(), Counter()
    repos = c["repositoryContributions"]["nodes"]
    calendar = c["contributionCalendar"]
    total_public = sum(r["repository"]["visibility"] == "PUBLIC" for r in repos)
    for key in KINDS:
        total_public += sum(g["contributions"]["totalCount"]
                            for g in c[key+"ContributionsByRepository"]
                            if g["repository"]["visibility"] == "PUBLIC")
    if (not c["restrictedContributionsCount"] and total_public == calendar["totalContributions"]):
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                d = date.fromisoformat(day["date"])
                if first <= d <= last and day["contributionCount"]:
                    days[d] = day["contributionCount"]
        if sum(days.values()) != total_public:
            raise RuntimeError("Incomplete calendar.")
        for group in c["commitContributionsByRepository"]:
            if group["repository"]["databaseId"] == REPO_ID:
                reported = group["contributions"]["totalCount"]
                if sum(i["commitCount"] for i in group["contributions"]["nodes"]) != reported:
                    break
                for item in group["contributions"]["nodes"]:
                    own[date.fromisoformat(item["occurredAt"][:10])] += item["commitCount"]
        else:
            return days, own
        days.clear()
    incomplete = len(repos) != c["totalRepositoryContributions"]
    for row in repos:
        if row["repository"]["visibility"] == "PUBLIC":
            days[date.fromisoformat(row["occurredAt"][:10])] += 1
    for key, kind in KINDS.items():
        total = 0
        for group in c[key+"ContributionsByRepository"]:
            repo = group["repository"]
            items = group["contributions"]
            for row in items["nodes"]:
                n = row.get("commitCount", 1)
                total += n
                if repo["visibility"] == "PUBLIC":
                    d = date.fromisoformat(row["occurredAt"][:10])
                    days[d] += n
                    if key == "commit" and repo["databaseId"] == REPO_ID:
                        own[d] += n
        incomplete |= total != c["total"+kind+"Contributions"]
    if not incomplete:
        return days, own
    if first == last:
        raise RuntimeError("Incomplete public activity. Refusing to guess.")
    mid = first + (last-first)//2
    a, b = public_days(first, mid, uid)
    x, y = public_days(mid+timedelta(1), last, uid)
    return a+x, b+y
