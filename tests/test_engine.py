"""Engine tests for the package. The Evolune backend runs the same engine file
and carries the full suite; these pin the behaviour a user of the Action
depends on, with no network and no Evolune account."""
from __future__ import annotations

import base64
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from evolune_gate import (  # noqa: E402
    STATUS_BLOCKED, STATUS_NEEDS_APPROVAL, STATUS_PASS, STATUS_SKIPPED, GateContext, GateRules, build_statement,
    evaluate, identify, pae,
)
from evolune_gate.config import load_rules  # noqa: E402

AGENT_COMMIT = {"sha": "1" * 40, "author_login": "ravi",
                "message": "fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>"}


def ctx(**over):
    base = {"repo": "acme/api", "number": 1, "head_sha": "f" * 40, "head_ref": "feature/x",
            "author_login": "ravi", "author_type": "User",
            "commits": [AGENT_COMMIT], "files": [{"path": "src/a.py", "additions": 1, "deletions": 0}], "reviews": []}
    base.update(over)
    return GateContext.from_dict(base)


def test_human_pr_is_skipped():
    assert evaluate(ctx(commits=[{"sha": "2" * 40, "author_login": "ravi", "message": "x"}]), GateRules()).status == STATUS_SKIPPED


def test_agent_pr_needs_a_human_who_is_not_the_operator():
    v = evaluate(ctx(reviews=[{"login": "ravi", "state": "APPROVED", "submitted_at": "a"}]), GateRules())
    assert v.status == STATUS_NEEDS_APPROVAL
    v = evaluate(ctx(reviews=[{"login": "meera", "state": "APPROVED", "submitted_at": "a"}]), GateRules())
    assert v.status == STATUS_PASS


def test_identity_vendors():
    assert identify(ctx()).vendor == "claude_code"
    assert identify(ctx(author_login="devin-ai-integration[bot]", author_type="Bot", commits=[])).vendor == "devin"
    assert identify(ctx(commits=[], head_ref="copilot/x")).vendor == "github_copilot"


def test_blocked_agent():
    v = evaluate(ctx(reviews=[{"login": "meera", "state": "APPROVED", "submitted_at": "a"}]),
                 GateRules(blocked_agents=["claude_code"]))
    assert v.status == STATUS_BLOCKED


def test_rules_file_round_trip(tmp_path):
    p = tmp_path / "gate.json"
    p.write_text(json.dumps({"gate": {"min_approvers": 2, "protected_paths": ["infra/**"]}}), encoding="utf-8")
    rules = GateRules.from_dict(load_rules(str(p)))
    assert rules.min_approvers == 2 and rules.protected_paths == ["infra/**"]
    assert load_rules(str(tmp_path / "missing.yml")) is None


def test_statement_and_pae():
    c = ctx()
    st = build_statement(c, evaluate(c, GateRules()), evaluated_at="t", evaluator="e")
    assert st["_type"] == "https://in-toto.io/Statement/v1"
    payload = json.dumps(st, sort_keys=True, separators=(",", ":")).encode()
    assert pae("application/vnd.in-toto+json", payload).startswith(b"DSSEv1 28 application/vnd.in-toto+json ")
    assert base64.b64decode(base64.b64encode(payload)) == payload


def test_editing_the_rules_file_needs_a_human_even_at_zero():
    edit = ctx(files=[{"path": ".evolune/gate.yml", "additions": 1, "deletions": 1}])
    assert evaluate(edit, GateRules(min_approvers=0)).status == STATUS_NEEDS_APPROVAL
    assert evaluate(ctx(), GateRules(min_approvers=0)).status == STATUS_PASS
    approved = ctx(files=[{"path": ".evolune/gate.yml"}],
                   reviews=[{"login": "meera", "state": "APPROVED", "submitted_at": "a"}])
    assert evaluate(approved, GateRules(min_approvers=0)).status == STATUS_PASS


def test_rules_parse_from_text():
    from evolune_gate.config import parse_rules
    assert parse_rules('{"gate": {"min_approvers": 3}}', "gate.json") == {"min_approvers": 3}
    assert parse_rules("", ".evolune/gate.yml") is None
    assert parse_rules(None, ".evolune/gate.yml") is None
