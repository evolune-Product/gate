"""Evolune Gate — identify the AI agent behind a pull request and enforce an
approval policy at the merge, whichever vendor's agent wrote it."""
from .engine import (  # noqa: F401
    ENGINE_VERSION,
    PREDICATE_TYPE,
    STATEMENT_TYPE,
    STATUS_BLOCKED,
    STATUS_NEEDS_APPROVAL,
    STATUS_PASS,
    STATUS_SKIPPED,
    VENDORS,
    GateContext,
    GateRules,
    Identity,
    Verdict,
    build_statement,
    context_from_github,
    evaluate,
    identify,
    pae,
    summary_markdown,
)

__version__ = ENGINE_VERSION
