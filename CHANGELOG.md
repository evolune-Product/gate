# Changelog

## 1.0.2

Security fixes from a pre-production review.

- **An approval of an older commit no longer counts.** A human approved commit A, the agent pushed commit B, and the gate passed B on that approval. Only an approval of the pull request's latest commit now counts (`require_fresh_approval`, on by default; set it to `false` to go back).
- **A pull request too large for GitHub to list in full fails closed.** The gate read at most 300 files, so a protected path or a size cap could hide past them. It now reads up to GitHub's own caps (3000 files, 250 commits) and, when GitHub returns fewer than the pull request has, requires a human, and a protected-path approver when there are protected paths. Size caps use GitHub's count.
- **The gate's comment can no longer be pre-empted.** Anyone could paste the comment marker into a comment of their own and the gate would try to edit it. Only a comment written by a bot account is treated as the gate's.


## 1.0.1

Fixes found by an end-to-end test on a real repository. Upgrade by keeping `@v1`; to get the new reporting, update your workflow as in the README's Quick start.

- **Security: a pull request could relax its own rules.** The gate read `.evolune/gate.yml` from the checkout, which on a pull request is the pull request's own version, so a change that set `min_approvers: 0` approved itself. The rules are now always read from the base branch through the API, and a pull request that edits the rules file always needs a human approval. The GitHub App read the file at the pull request's head commit and is fixed the same way.
- **The verdict is now one commit status, `Evolune Gate`, that every run updates** (success, pending or failure). Before, each run left its own job result, so a pull request stayed red after a valid approval because the failing run from when it was opened was still there. Require the status in your branch rule and set `fail-on: never`. This needs `statuses: write`; without it the gate warns and carries on as before. The GitHub App now updates its existing check run on the same commit instead of adding a new one.
- No checkout step is needed any more.
- The README now says that private repositories on GitHub's Free plan cannot require status checks, so there the gate cannot block a merge.

## 1.0.0

First public release.

- Identifies the agent behind a pull request: Claude Code, GitHub Copilot coding agent, OpenAI Codex, Devin, Cursor, Google Jules, Gemini, Amazon Kiro, OpenHands, Aider, Sweep, Factory and EvoluneOS, with Dependabot and Renovate classed as automation. Each identification carries a confidence level and the human operator.
- Enforces one approval policy at the merge from `.evolune/gate.yml`: minimum human approvals, the operator cannot approve their own agent's work, bots never count, protected paths with named approvers, size caps, and allowed or blocked agents.
- Writes an in-toto Statement v1 in a DSSE envelope for every verdict. Hosted mode signs it with Ed25519; local mode writes it unsigned with its digest.
- Hosted mode: with an Evolune API key, the workspace's approval policy is laid over the repository file and verdicts are recorded in the workspace.
- `evolune-gate-verify` checks a signed attestation against the published public key.
