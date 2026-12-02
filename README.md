# Evolune Gate

**Every AI coding agent now governs itself inside its own console. Nothing governs the merge across all of them.**

Evolune Gate is a GitHub Action (and a GitHub App) that works out *which* agent authored a pull request — Claude Code, GitHub Copilot, OpenAI Codex, Devin, Cursor, Jules, Kiro, OpenHands, Aider and more — and enforces one approval policy at the merge, whichever tool opened it:

- **A human who is not the agent's operator must approve.** The person who ran the agent cannot wave its work through.
- **Protected paths need a named approver.** `infra/**`, migrations, workflows — whatever you list.
- **Bots never count as approvers.** A review bot's "LGTM" is advice, not sign-off.
- **A signed attestation is produced for every verdict** — an in-toto Statement in a DSSE envelope — so an auditor can prove who approved what, under which policy, without trusting anyone's dashboard.

No Evolune account is needed. Add the Action, optionally add a rules file, done.

## Quick start

```yaml
# .github/workflows/evolune-gate.yml
name: Evolune Gate
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  pull_request_review:
    types: [submitted, dismissed]
permissions:
  contents: read
  pull-requests: write
  statuses: write
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: evolune-Product/gate@v1
        with:
          fail-on: never
```

No checkout step is needed: the gate reads the pull request and the rules through the API.

## Enforcing it

The gate reports its verdict as one commit status named **`Evolune Gate`**, and every run updates that same status: **success** when the policy is met (or the change is not agent-authored), **pending** while approvals are missing, **failure** when it is blocked.

To make the policy binding, add a branch protection rule or ruleset on your default branch that **requires the `Evolune Gate` status**. A pull request then cannot merge until the gate passes, and it turns green the moment the right approval lands.

- Require the **status**, not the job. The job runs once per event (opened, each review, each push), and GitHub keeps every run's result, so an early failing run would stay red beside the later passing one. That is why the Quick start sets `fail-on: never`.
- **Private repositories on GitHub's Free plan cannot require status checks.** GitHub only offers branch protection there on public repositories or paid plans. Without it, the gate still evaluates, comments and sets its status, but it cannot stop a merge; it is advice.

## Rules file (optional)

`.evolune/gate.yml` in the repository root. **The gate always reads it from the pull request's base branch**, never from the pull request itself, so a change cannot relax the rules that judge it. A pull request that edits the rules file always needs at least one human approval, and its new rules apply only once it is merged.

```yaml
gate:
  min_approvers: 1
  operator_cannot_approve: true
  protected_paths: ["infra/**", "db/migrations/**", ".github/workflows/**"]
  protected_path_approvers: [your-cto, platform-lead]
  blocked_agents: []          # vendor keys, e.g. [unknown_bot]
  scope: agents               # or "all" to gate human PRs the same way
```

Every key is optional; see [`examples/gate.yml`](examples/gate.yml) for all of them.

## What it detects

| Vendor | Signals |
|---|---|
| Claude Code | `Co-Authored-By: Claude <noreply@anthropic.com>`, "Generated with Claude Code" |
| GitHub Copilot coding agent | `copilot-swe-agent[bot]` author, Copilot co-author trailer, `copilot/` branches |
| OpenAI Codex | `codex/` branches, Codex connector bot, co-author trailer |
| Devin | `devin-ai-integration[bot]`, "Link to Devin run" |
| Cursor | `cursoragent`, `Cursor Agent <cursoragent@cursor.com>`, `cursor/` branches |
| Google Jules, Gemini, Amazon Kiro, OpenHands, Aider, Sweep, Factory, EvoluneOS | bot logins, trailers, branch prefixes |
| Dependabot, Renovate | classified as automation, not AI |

A disclosed signal (bot author, co-author trailer) is **high** confidence; a branch prefix or message marker alone is **medium**; an unrecognised `[bot]` author is **low** and reported as `unknown_bot`. The **operator** — the accountable human — is the PR author for a human-opened PR, otherwise the "Requested by" line, the assignee, or the first human committer.

## Hosted mode

With an Evolune API key (scope `gate:write`), the Action sends the PR context to your Evolune workspace:

- your project's **approval policy** is laid over the repo file (min approvers, protected paths, size caps, review-score floor),
- the attestation comes back **signed** with the platform key published at `GET /gate/public-key`,
- every verdict lands on the **Gate page** and in the hash-chained audit ledger.

```yaml
      - uses: evolune-Product/gate@v1
        with:
          evolune-api-key: ${{ secrets.EVOLUNE_API_KEY }}
```

Or install the **Evolune Gate GitHub App** instead of the Action: it keeps one `Evolune Gate` check run and one comment per PR up to date, with no workflow file at all. Require that check in your branch rule.

## Verifying an attestation

```bash
pip install "evolune-gate[verify] @ git+https://github.com/evolune-Product/gate@v1"
evolune-gate-verify evolune-gate-attestation.intoto.json --api https://api.evoluneos.com
```

Exit codes: `0` the signature verifies, `1` it does not, `2` the attestation is unsigned (local mode). Pass `--public-key` instead of `--api` to verify offline against a key you already hold.

The envelope is standard [DSSE](https://github.com/secure-systems-lab/dsse) over an [in-toto Statement v1](https://github.com/in-toto/attestation); `predicateType` is `https://evoluneos.com/attestations/governed-change/v1`. Local-mode attestations are unsigned (a runner has no key to sign with) and carry the statement and its digest only.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `github-token` | `${{ github.token }}` | Reads the PR and the base-branch rules; posts the comment and status |
| `evolune-api-key` | — | Hosted mode |
| `evolune-api-url` | `https://api.evoluneos.com` | Hosted mode endpoint |
| `config-path` | `.evolune/gate.yml` | Rules file, read from the base branch |
| `comment` | `true` | Post and keep updating one PR comment |
| `status-context` | `Evolune Gate` | Commit status to set and keep updating (`statuses: write`); `none` turns it off |
| `fail-on` | `needs_approval` | When the job itself fails: `needs_approval`, `blocked` or `never`. Use `never` when a branch rule requires the status |
| `attestation-path` | `evolune-gate-attestation.intoto.json` | Where the attestation is written |

Outputs: `status`, `agent`, `operator`, `attestation-path`, `attestation-digest`, `details-url`.

## Versions

`@v1` follows the latest 1.x release; pin `@v1.0.2` (or a commit SHA) for an exact version. Releases are listed in [CHANGELOG.md](CHANGELOG.md).

## Runners and forks

- The Action runs on the runner's own `python3` (3.10 or newer) with nothing to install: Linux and macOS runners. PyYAML is used to read the rules file when present; a JSON rules file needs nothing at all.
- On a pull request **from a fork**, GitHub gives the job a read-only token and no secrets. The gate still evaluates, and the verdict is in the job summary, but it cannot post its comment or its status, and hosted mode is unavailable. If your branch rule requires the `Evolune Gate` status, a fork's pull request waits until a maintainer merges it another way. For repositories that take many fork contributions, install the GitHub App instead: it reports on forks too.

## Design notes

- `evolune_gate/engine.py` is pure Python, standard library only, and is the same file the Evolune backend runs. A verdict never depends on which path produced it.
- Approval counting uses the **latest review state per login**: a later "changes requested" cancels an earlier approval.
- **Only an approval of the latest commit counts** (`require_fresh_approval`, on by default). A push after the approval needs a fresh one, the same as GitHub's "dismiss stale approvals".
- If GitHub returns fewer files or commits than the pull request has (it caps at 3000 files and 250 commits), the gate fails closed: a human must approve, and a protected-path approver when you have protected paths.
- The gate never reads code and never calls a model. It reads what GitHub already records about the PR.

Apache-2.0. Built by [Evolune EdgeTech](https://evolune.in) — see [evoluneos.com/the-gate](https://evoluneos.com/the-gate).
