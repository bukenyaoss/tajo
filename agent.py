import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime

API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN")
REPOSITORIES = [
    "bukenyaoss/tajo",
    "bukenyaoss/Tajo-projects",
]

def github_get(path):
    request = urllib.request.Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        if error.code in [403, 404] and "traffic" in path:
            return None
        raise RuntimeError(f"GitHub returned HTTP {error.code} for {path}: {details}") from error

def check_review_requests(repo, pull_request, username):
    reviewers = github_get(f"/repos/{repo}/pulls/{pull_request['number']}/requested_reviewers")
    return any(person["login"].lower() == username.lower() for person in reviewers.get("users", []))

def check_status(repo, pull_request):
    sha = pull_request["head"]["sha"]
    result = github_get(f"/repos/{repo}/commits/{sha}/check-runs")
    runs = result.get("check_runs", []) if result else []
    failed = [run["name"] for run in runs if run.get("conclusion") in {"failure", "timed_out", "action_required"}]
    pending = [run["name"] for run in runs if run.get("status") != "completed"]
    return failed, pending

def daily_report(repo):
    print(f"\n========== DAILY REPORT: {repo} ==========")
    print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    repo_info = github_get(f"/repos/{repo}")
    print(f"\nVIEWS & STARS:")
    print(f"  Stars: {repo_info.get('stargazers_count')}")
    print(f"  Forks: {repo_info.get('forks_count')}")
    print(f"  Watchers: {repo_info.get('watchers_count')}")
    print(f"  Open Issues: {repo_info.get('open_issues_count')}")
    views = github_get(f"/repos/{repo}/traffic/views")
    if views:
        print(f"  Views (last 14 days): {views.get('count')} total, {views.get('uniques')} unique people")
    else:
        print(f"  Views: Not available (need push access)")
    clones = github_get(f"/repos/{repo}/traffic/clones")
    if clones:
        print(f"  Clones (last 14 days): {clones.get('count')} total, {clones.get('uniques')} unique")
    else:
        print(f"  Clones: Not available")
    print(f"\nCOMMENTS / ISSUES:")
    issues = github_get(f"/repos/{repo}/issues?state=open&per_page=100")
    if not issues:
        print("  No open issues/comments. Good - nothing to fix!")
    else:
        for issue in issues:
            if "pull_request" in issue:
                continue
            print(f"  - Issue #{issue['number']}: {issue['title']} by {issue['user']['login']}")
            print(f"    Comments: {issue['comments']} | Link: {issue['html_url']}")
    print(f"\nWHAT NEEDS FIXING:")
    pulls = github_get(f"/repos/{repo}/pulls?state=open&per_page=100")
    needs_fix = False
    for pr in pulls:
        failed, pending = check_status(repo, pr)
        if failed:
            needs_fix = True
            print(f"  FAILED PR #{pr['number']} {pr['title']} - FAILED: {', '.join(failed)}")
            print(f"     FIX: Check the failed check on GitHub -> {pr['html_url']}/checks")
        elif pending:
            print(f"  PENDING PR #{pr['number']} {pr['title']} - Still running: {', '.join(pending)}")
    if not needs_fix and not issues:
        print("  All clean! No fixes needed today.")
    elif not needs_fix:
        print("  No failing checks. Just reply to issues above.")
    return pulls

def main():
    if not TOKEN:
        sys.exit("Set the GITHUB_TOKEN environment variable first.")
        username = os.environ.get("GITHUB_ACTOR", "bukenyaoss")
        print(f"Hello {username}! Your Daily Agent is running...")
    for repo in REPOSITORIES:
        pulls = daily_report(repo)
        print(f"\nPRs NEEDING YOUR REVIEW:")
        found = False
        for pr in pulls:
            if not check_review_requests(repo, pr, username):
                continue
            found = True
            failed, pending = check_status(repo, pr)
            print(f"  PR #{pr['number']}: {pr['title']} by {pr['user']['login']}")
            print(f"  Link: {pr['html_url']}")
            if failed:
                print(f"  Failed: {', '.join(failed)} - DON'T approve yet, fix first")
            elif pending:
                print(f"  Still running: {', '.join(pending)} - Wait")
            else:
                print(f"  Checks: OK - You can review and approve")
        if not found:
            print("  No PRs waiting for you today.")
    print("\n--- DONE: Agent finished ---")

if __name__ == "__main__":
    main()
