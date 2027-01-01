"""Publish only validated compatibility results. This job has no client or private checkout."""

import json
import os
import re
import subprocess
import sys
import time

from harness import CASES, CLIENTS, OBSERVED, VERSION, scenarios, tools


def api(*args, payload=None):
    return subprocess.run(["gh", "api", *args], input=json.dumps(payload) if payload else None,
                          text=True, capture_output=True, check=True, timeout=20).stdout


def open_reports(endpoint):
    for attempt in range(3):
        try:
            pages = json.loads(api("--paginate", "--slurp", endpoint + "?state=open&per_page=100"))
            return [issue["body"] or "" for page in pages for issue in page
                    if "pull_request" not in issue and issue["user"]["login"] == "github-actions[bot]"]
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
            if isinstance(error, subprocess.CalledProcessError) and not re.search(r"HTTP (408|429|5\d\d)", error.stderr):
                raise
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def report(row):
    client, version, case, reason = row
    if (client not in CLIENTS or not re.fullmatch(VERSION, version)
            or case not in scenarios(client) or reason not in OBSERVED):
        raise ValueError("invalid trial result")
    pin = tools("config.linux.toml")[client]
    marker = f"<!-- native-harness/{client}/{case} -->"
    repo, run = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    sha, ep = os.environ["GITHUB_SHA"], os.environ["EP_REVISION"]
    link = f"https://github.com/{repo}/actions/runs/{run}"
    title = f"{client} {version} failed the native {case} check"
    body = f"""{marker}
[Workflow run]({link}) · [dotfiles](https://github.com/{repo}/commit/{sha}) `{sha}` · EP `{ep}`

**Expected** {CASES[case]}

**Observed twice** {OBSERVED[reason]}

Reproduce on Linux x64 with `{client}@{version}` (Linux selector `{pin}`).
Use the two revisions above and the [{case} instructions](https://github.com/{repo}/blob/{sha}/engineering/docs/hooks-and-checks.md#native-clients).
Keep private traces out of this issue.
"""
    return marker, {"title": title, "body": body}


def main():
    rows = json.loads(os.environ["FAILURES"])
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected confirmed failures")
    reports = dict(map(report, rows))
    endpoint = "repos/" + os.environ["GITHUB_REPOSITORY"] + "/issues"
    existing = open_reports(endpoint)
    for marker, issue in reports.items():
        if any(marker in body for body in existing):
            print("Already open", marker)
            continue
        try:
            answer = json.loads(api(endpoint, "--method", "POST", "--input", "-", payload=issue))
            print("Opened issue", int(answer["number"]))
        except (subprocess.SubprocessError, ValueError, KeyError):
            # A lost response can mean the issue already exists. Never replay the POST.
            if not any(marker in body for body in open_reports(endpoint)):
                raise
            print("Confirmed after lookup", marker)


if __name__ == "__main__":
    try:
        main()
    except (subprocess.SubprocessError, ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"Cannot publish native compatibility report ({type(exc).__name__}). Check the job inputs and issue permissions.")
