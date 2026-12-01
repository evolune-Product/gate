# Changelog

## 1.0.0

First public release.

- Identifies the agent behind a pull request: Claude Code, GitHub Copilot coding agent, OpenAI Codex, Devin, Cursor, Google Jules, Gemini, Amazon Kiro, OpenHands, Aider, Sweep, Factory and EvoluneOS, with Dependabot and Renovate classed as automation. Each identification carries a confidence level and the human operator.
- Enforces one approval policy at the merge from `.evolune/gate.yml`: minimum human approvals, the operator cannot approve their own agent's work, bots never count, protected paths with named approvers, size caps, and allowed or blocked agents.
- Writes an in-toto Statement v1 in a DSSE envelope for every verdict. Hosted mode signs it with Ed25519; local mode writes it unsigned with its digest.
- Hosted mode: with an Evolune API key, the workspace's approval policy is laid over the repository file and verdicts are recorded in the workspace.
- `evolune-gate-verify` checks a signed attestation against the published public key.
