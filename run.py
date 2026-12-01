"""Evolune Gate — GitHub Action entrypoint.

Reads the workflow event, fetches the pull request with the job's
GITHUB_TOKEN, works out which agent authored it, evaluates the policy, and
reports: a job summary, a PR comment it keeps updating, an attestation file,
and an exit code that fails the job when the policy is not met.

Two modes, chosen by whether `evolune-api-key` is set:

  local   everything runs here, from `.evolune/gate.yml`; the attestation is
          unsigned (no key on a runner to sign with)
  hosted  the context is sent to Evolune, the workspace's approval policy is
          laid over the repo file, and the attestation comes back signed by
          the platform key published at /gate/public-key
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from evolune_gate import config, github_api  # noqa: E402
from evolune_gate.engine import (  # noqa: E402
    ENGINE_VERSION, STATUS_BLOCKED, STATUS_NEEDS_APPROVAL, STATUS_SKIPPED, GateRules, build_statement,
    context_from_github, evaluate, summary_markdown,
)


def _input(name: str, default: str = "") -> str:
    return os.environ.get("INPUT_" + name.upper().replace("-", "_"), default).strip() or default


def _output(name: str, value) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def _summary(markdown: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown + "\n")


def _event() -> dict:
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _pr_number(event: dict) -> int | None:
    pr = event.get("pull_request") or (event.get("issue") or {}).get("pull_request") and event.get("issue")
    if pr and pr.get("number"):
        return int(pr["number"])
    override = _input("pr-number")
    return int(override) if override.isdigit() else None


def _hosted(api_url: str, api_key: str, ctx, repo_rules) -> dict:
    body = json.dumps({"context": ctx.as_dict(), "repo_rules": repo_rules,
                       "evaluator": f"evolune-gate/action@{os.environ.get('GITHUB_WORKFLOW', 'workflow')}"}).encode()
    req = urllib.request.Request(f"{api_url.rstrip('/')}/v1/gate/evaluate", data=body, method="POST", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "evolune-gate",
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise SystemExit(f"::error::evolune-gate: Evolune API answered {exc.code}: {detail}")


def main() -> int:
    token = _input("github-token") or os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    event = _event()
    number = _pr_number(event)
    if not (token and repo and number):
        print("::warning::evolune-gate: not a pull request event (or no token); nothing to gate")
        _output("status", "skipped")
        return 0

    try:
        pr, commits, files, reviews = github_api.pull_bundle(token, repo, number)
    except github_api.GitHubError as exc:
        print(f"::error::evolune-gate: could not read the pull request: {exc}")
        return 1
    ctx = context_from_github(pr, commits, files, reviews)
    if not ctx.repo:
        ctx.repo = repo

    repo_rules = config.load_rules(_input("config-path", ".evolune/gate.yml"))
    api_key = _input("evolune-api-key")
    api_url = _input("evolune-api-url", "https://api.evoluneos.com")

    if api_key:
        result = _hosted(api_url, api_key, ctx, repo_rules)
        verdict_d = result["verdict"]
        status = verdict_d["status"]
        envelope = result.get("attestation")
        digest = result.get("attestation_digest")
        markdown = result["summary_markdown"]
        details = result.get("details_url")
        mode = "hosted"
    else:
        rules = GateRules.from_dict(repo_rules, source="repo-yaml") if repo_rules else GateRules()
        verdict = evaluate(ctx, rules)
        verdict_d = verdict.as_dict()
        status = verdict.status
        envelope, digest, details = None, None, None
        if status != STATUS_SKIPPED:
            statement = build_statement(ctx, verdict, evaluated_at=datetime.now(timezone.utc).isoformat(),
                                        evaluator=f"evolune-gate/action-local@{os.environ.get('GITHUB_WORKFLOW', 'workflow')}")
            payload = json.dumps(statement, sort_keys=True, separators=(",", ":")).encode()
            envelope = {"payloadType": "application/vnd.in-toto+json",
                        "payload": base64.b64encode(payload).decode(), "signatures": []}
            digest = hashlib.sha256(payload).hexdigest()
        markdown = summary_markdown(ctx, verdict, attestation_digest=digest)
        mode = "local"

    ident = verdict_d.get("identity") or {}
    print(f"evolune-gate v{ENGINE_VERSION} [{mode}] {repo}#{number}: {status}"
          f" — {ident.get('vendor_name') or 'human'} (operator: {ident.get('operator') or '-'})")
    for reason in verdict_d.get("reasons") or []:
        print(f"  - {reason}")

    att_path = _input("attestation-path", "evolune-gate-attestation.intoto.json")
    if envelope:
        with open(att_path, "w", encoding="utf-8") as f:
            json.dump(envelope, f)
        _output("attestation-path", att_path)

    _summary(markdown)
    if _input("comment", "true").lower() in ("1", "true", "yes") and status != STATUS_SKIPPED:
        try:
            github_api.upsert_comment(token, repo, number, markdown)
        except github_api.GitHubError as exc:
            print(f"::warning::evolune-gate: could not post the PR comment ({exc}); "
                  f"grant `pull-requests: write` to the job")

    _output("status", status)
    _output("agent", ident.get("vendor") or "")
    _output("operator", ident.get("operator") or "")
    _output("attestation-digest", digest or "")
    if details:
        _output("details-url", details)

    fail_on = _input("fail-on", "needs_approval")
    if status == STATUS_BLOCKED and fail_on in ("blocked", "needs_approval"):
        print("::error::evolune-gate: blocked by policy")
        return 1
    if status == STATUS_NEEDS_APPROVAL and fail_on == "needs_approval":
        print("::error::evolune-gate: waiting for the approvals the policy requires")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
