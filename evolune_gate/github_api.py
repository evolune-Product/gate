"""A minimal GitHub REST client on the standard library, for the Action.

urllib rather than requests so the Action has no install step: it runs on
the runner's system Python the moment a workflow references it.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")


class GitHubError(Exception):
    pass


def _request(token: str, method: str, path: str, *, params: dict | None = None, body: dict | None = None):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "evolune-gate",
        **({"Content-Type": "application/json"} if data else {}),
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise GitHubError(f"{method} {path} -> {exc.code}: {detail}") from None
    except urllib.error.URLError as exc:
        raise GitHubError(f"{method} {path} -> {exc.reason}") from None


def get(token: str, path: str, params: dict | None = None):
    return _request(token, "GET", path, params=params)


def paged(token: str, path: str, max_pages: int = 3) -> list[dict]:
    out: list[dict] = []
    for page in range(1, max_pages + 1):
        items = get(token, path, {"per_page": 100, "page": page})
        if not isinstance(items, list):
            break
        out.extend(items)
        if len(items) < 100:
            break
    return out


def pull_bundle(token: str, repo: str, number: int):
    pr = get(token, f"/repos/{repo}/pulls/{number}")
    # Up to GitHub's own caps (250 commits, 3000 files per pull request); the
    # engine compares what came back with the PR's totals and fails closed.
    commits = paged(token, f"/repos/{repo}/pulls/{number}/commits", max_pages=3)
    files = paged(token, f"/repos/{repo}/pulls/{number}/files", max_pages=30)
    reviews = paged(token, f"/repos/{repo}/pulls/{number}/reviews")
    return pr, commits, files, reviews


def get_file(token: str, repo: str, path: str, ref: str) -> str | None:
    """A file's text at `ref`, or None when it does not exist there."""
    try:
        data = get(token, f"/repos/{repo}/contents/{urllib.parse.quote(path)}", {"ref": ref})
    except GitHubError as exc:
        if "-> 404" in str(exc):
            return None
        raise
    if isinstance(data, dict) and data.get("encoding") == "base64" and data.get("content"):
        import base64
        return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    return None


def set_status(token: str, repo: str, sha: str, *, state: str, context: str, description: str,
               target_url: str | None = None) -> None:
    """One commit status per context: each call replaces the last, so the
    pull request always shows the current verdict and never a stale one."""
    body = {"state": state, "context": context, "description": description[:140]}
    if target_url:
        body["target_url"] = target_url
    _request(token, "POST", f"/repos/{repo}/statuses/{sha}", body=body)


COMMENT_MARKER = "<!-- evolune-gate -->"


def upsert_comment(token: str, repo: str, number: int, body: str) -> int:
    text = f"{COMMENT_MARKER}\n{body}"
    for c in paged(token, f"/repos/{repo}/issues/{number}/comments", max_pages=2):
        # A bot's comment only (the job token posts as github-actions[bot]):
        # anyone can paste the marker into a comment of their own.
        if (c.get("user") or {}).get("type") == "Bot" and COMMENT_MARKER in (c.get("body") or ""):
            out = _request(token, "PATCH", f"/repos/{repo}/issues/comments/{c['id']}", body={"body": text})
            return int(out.get("id") or c["id"])
    out = _request(token, "POST", f"/repos/{repo}/issues/{number}/comments", body={"body": text})
    return int(out.get("id") or 0)
