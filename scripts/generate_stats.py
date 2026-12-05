"""Generate a GitHub profile stats card as a repository-hosted SVG."""

import html
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


QUERY = """query($login: String!, $cursor: String) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, privacy: PUBLIC) {
      nodes { stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""


def fetch_stats(username: str, token: str) -> dict[str, int]:
    totals = {"stars": 0}
    cursor = None
    while True:
        payload = json.dumps({"query": QUERY, "variables": {"login": username, "cursor": cursor}}).encode()
        request = Request(
            "https://api.github.com/graphql",
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "github-profile-stats-generator",
            },
        )
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            raise ValueError(f"GitHub GraphQL error: {result['errors'][0]['message']}")
        user = result.get("data", {}).get("user")
        if not user:
            raise ValueError(f"GitHub user not found: {username}")
        contributions = user["contributionsCollection"]
        for field, key in (
            ("totalCommitContributions", "commits"),
            ("totalPullRequestContributions", "pull_requests"),
            ("totalIssueContributions", "issues"),
            ("totalRepositoryContributions", "repositories"),
        ):
            totals[key] = contributions[field]
        repos = user["repositories"]
        totals["stars"] += sum(repo["stargazerCount"] for repo in repos["nodes"])
        if not repos["pageInfo"]["hasNextPage"]:
            return totals
        cursor = repos["pageInfo"]["endCursor"]


def render_svg(username: str, stats: dict[str, int], theme: str = "dark") -> str:
    if theme not in {"dark", "light"}:
        raise ValueError("theme must be dark or light")
    bg, border, title, label, accent = (
        ("#1a1b27", "#2f334d", "#70a5fd", "#a9b1d6", "#bf91f3")
        if theme == "dark" else ("#ffffff", "#d0d7de", "#0969da", "#57606a", "#8250df")
    )
    metrics = (
        ("Total Stars Earned", "stars", "★"),
        ("Commits This Year", "commits", "◷"),
        ("Pull Requests This Year", "pull_requests", "⑂"),
        ("Issues This Year", "issues", "!"),
        ("Repositories This Year", "repositories", "▤"),
    )
    rows = []
    for index, (name, key, icon) in enumerate(metrics):
        y = 57 + index * 22
        rows.append(
            f'<text x="28" y="{y}" fill="{accent}" font-size="15">{icon}</text>'
            f'<text x="52" y="{y}" fill="{label}" font-size="13">{name}</text>'
            f'<text x="410" y="{y}" text-anchor="end" fill="{title}" font-size="13" font-weight="600">{stats[key]:,}</text>'
        )
    safe_user = html.escape(username)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="450" height="165" viewBox="0 0 450 165" role="img" aria-labelledby="title desc">
  <title id="title">{safe_user}'s GitHub stats</title>
  <desc id="desc">Public GitHub stars, contributions, pull requests, issues, and repositories contributed to.</desc>
  <rect x="1" y="1" width="448" height="163" rx="8" fill="{bg}" stroke="{border}"/>
  <text x="24" y="30" fill="{title}" font-size="18" font-weight="700">{safe_user}'s GitHub Stats</text>
  {''.join(rows)}
</svg>
'''


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    username = os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not token or not username:
        raise SystemExit("GITHUB_TOKEN and GITHUB_REPOSITORY_OWNER are required")
    stats = fetch_stats(username, token)
    output = Path("dist")
    output.mkdir(exist_ok=True)
    for theme in ("dark", "light"):
        (output / f"github-stats-{theme}.svg").write_text(
            render_svg(username, stats, theme), encoding="utf-8"
        )
    print("Generated profile stats SVGs")


if __name__ == "__main__":
    main()
