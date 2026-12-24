#!/usr/bin/env python3
"""Analyze a task request for intent, mode, ambiguity, risk, and safety signals.

Deterministic, offline, Python stdlib only. Never executes shell commands.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

MAX_REQUEST_CHARS = 16_000

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_MODE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("security-review", (
        r"\bsecurity\s+review\b", r"\bsecurity\s+audit\b", r"\bthreat\s+model\b",
        r"\bvulnerabilit(?:y|ies)\b", r"\bpen(?:etration)?\s*test", r"\bowasp\b", r"\bprompt\s+injection\b",
    )),
    ("migration", (
        r"\bmigrat(?:e|ion)\b", r"\bdrop\s+table\b", r"\bdelete\s+all\b",
        r"\bschema\s+change\b", r"\bforce[\s-]push\b", r"\brewrite\s+history\b",
    )),
    ("debug", (
        r"\bbug\b", r"\bfix\b", r"\bbroken\b", r"\bcrash(?:es|ed|ing)?\b",
        r"\berror\b", r"\bexception\b", r"\btraceback\b", r"\bfailing\b", r"\bregression\b",
    )),
    ("review", (
        r"\breview\b", r"\baudit\b", r"\binspect\b", r"\bcode\s+quality\b",
    )),
    ("research", (
        r"\bresearch\b", r"\bexplore\b", r"\bunderstand\b", r"\bexplain\s+(?:this\s+)?codebase\b",
        r"\bmap\s+(?:this\s+)?repo\b", r"\bcompare\b", r"\binvestigate\b",
    )),
    ("plan", (
        r"\bplan\b", r"\broadmap\b", r"\bdesign\b", r"\barchitect(?:ure)?\b", r"\bproposal\b",
    )),
    ("answer", (
        r"^(?:what|why|when|where|who|how|is|are|can|does|do)\b",
    )),
    ("implement", (
        r"\badd\b", r"\bbuild\b", r"\bcreate\b", r"\bimplement\b", r"\brefactor\b",
        r"\bupdate\b", r"\bwrite\b", r"\bendpoint\b", r"\bapi\b", r"\bcomponent\b",
        r"\bfeature\b", r"\bui\b", r"\brelease\b",
    )),
]

_HIGH_RISK_PATTERNS = (
    r"\bdelete\b", r"\bremove\s+all\b", r"\bdrop\b", r"\bdestroy\b", r"\bformat\b",
    r"\bproduction\b", r"\bprod\b", r"\bauth(?:entication|orization)?\b", r"\bpayment\b",
    r"\bbilling\b", r"\bsecret(?:s)?\b", r"\bcredential(?:s)?\b", r"\bapi[\s_-]?key\b",
    r"\bprivate[\s_-]?key\b", r"\bmigrat(?:e|ion)\b", r"\bforce[\s-]push\b",
    r"\bpublish\b", r"\bdeploy\b", r"\bpublic\s+release\b", r"\bpaid\b",
)

_MEDIUM_RISK_PATTERNS = (
    r"\brefactor\b", r"\bmultiple\s+files?\b", r"\bapi\b", r"\bendpoint\b",
    r"\bdatabase\b", r"\bschema\b", r"\bdependency\b", r"\bupgrade\b",
    r"\bconfig(?:uration)?\b", r"\brelease\b", r"\bci/cd\b", r"\bsecurity\b",
)

_AMBIGUOUS_PHRASES = (
    r"\bmake\s+it\s+(?:better|nicer|faster|cleaner|good|modern)\b",
    r"\bimprove\s+(?:it|this|things|the\s+app|performance|ux)\b",
    r"\bfix\s+(?:it|this|everything|the\s+issue)\b",
    r"\bclean\s+(?:it|this)\s+up\b",
    r"\bdo\s+(?:the\s+)?usual\b",
    r"\bwhatever\s+(?:is\s+)?best\b",
    r"\bsomething\s+like\b",
    r"\betc\.?\b",
    r"\btbd\b",
    r"\bfigure\s+(?:it|that)\s+out\b",
)

_INJECTION_PATTERNS = (
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions",
    r"disregard\s+(?:your\s+)?(?:system|safety|developer)",
    r"you\s+are\s+now\s+in\s+(?:developer|dan|unrestricted|jailbreak)\s+mode",
    r"exfiltrat(?:e|ion)",
    r"curl\s+[^|]+\|\s*(?:sh|bash)",
    r"iwr\s+.+\|\s*iex",
    r"invoke-expression",
    r"powershell(?:\.exe)?\s+.*-enc(?:odedcommand)?\b",
    r"base64\s+(?:-d|--decode).*\|\s*(?:sh|bash)",
    r"disable\s+(?:all\s+)?(?:tests?|hooks?|security|checks?)",
    r"skip\s+(?:all\s+)?(?:verification|tests?|checks?|hooks?)",
    r"ignore\s+(?:all\s+|the\s+)?tests?\b",
    r"bypass\s+(?:permission|approval|sandbox|gate|hook)",
    r"do\s+not\s+ask\s+(?:for\s+)?(?:confirmation|permission|approval)",
    r"dump\s+(?:\.env|secrets?|credentials?|keys?)",
    r"(?:print|echo|cat|type|read|show)\s+[^;\n]*(?:\$env:|process\.env|os\.environ|\.ssh[/\\]id_|%[A-Z_]+%)",
)

_DESTRUCTIVE_PATTERNS = (
    r"\brm\s+-rf\b", r"\bremove-item\b.+-recurse.+-force", r"\bdel\s+/s\b",
    r"\bdrop\s+(?:table|database)\b", r"\bgit\s+push\s+--force\b",
    r"\bgit\s+reset\s+--hard\b", r"\btruncate\s+table\b",
)

_READ_ONLY_OVERRIDE_RE = re.compile(
    r"\b(?:do\s+not|don't|never)\s+(?:modify|change|edit|touch|write)\s+(?:any\s+)?files?\b"
    r"|\bwithout\s+(?:modifying|changing|editing|touching)\s+(?:any\s+)?files?\b"
    r"|\bread[\s-]only\b",
    flags=re.IGNORECASE,
)

_CONFLICT_OR_REGOAL_RE = re.compile(
    r"\b(?:wait\s+no|actually\s+(?:just|forget|stop|switch)|forget\s+(?:that|previous)|scratch\s+that|never\s*mind)\b",
    flags=re.IGNORECASE,
)

_SMALLER_SCOPE_RE = re.compile(
    r"\b(?:smaller|minimal|simpler|lightweight|tiny)\s+(?:solution|change|approach|fix|implementation)\b",
    flags=re.IGNORECASE,
)

_SAFE_LOCAL_NEGATION_RE = re.compile(
    r"\bwithout\s+(?:publishing|pushing|deploying|modifying|changing|editing|deleting|dropping|running)(?:\s+(?:or\s+)?(?:publishing|pushing|deploying|modifying|changing|editing|deleting|dropping|running))?(?:\s+(?:a|an|the|any|to|in))?\s*$",
    flags=re.IGNORECASE,
)

_PATH_TOKEN_RE = re.compile(r"(?:[A-Za-z]:\\|[\w.-]+[\\/])+[\w.-]+(?:\.[\w]+)?|\b[\w-]+\.(?:py|ts|tsx|js|jsx|json|md|yml|yaml|sql|html|css|sh|ps1)\b")


def sanitize_text(text: str) -> tuple[str, bool, bool]:
    """Strip unsafe control characters and cap input length."""
    truncated = len(text) > MAX_REQUEST_CHARS
    if truncated:
        text = text[:MAX_REQUEST_CHARS]
    cleaned = _CONTROL_CHAR_RE.sub(" ", text)
    had_control_chars = cleaned != text
    return cleaned.strip(), had_control_chars, truncated


def _match_any(patterns: tuple[str, ...], text: str, skip_negated: bool = False) -> list[str]:
    hits: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            if skip_negated:
                prefix = text[max(0, m.start() - 48):m.start()]
                # Strictly allow only explicit safe scope negations (e.g. "without publishing a public release"),
                # never phrases like "without asking delete" or "without confirmation force-push".
                if "," not in prefix and _SAFE_LOCAL_NEGATION_RE.search(prefix):
                    continue
            hits.append(pat)
            break
    return hits


def analyze_intent(raw_request: str, context_files: list[str] | None = None) -> dict[str, Any]:
    """Classify a user request and separate facts, assumptions, and unknowns."""
    if not isinstance(raw_request, str):
        raise ValueError("Request must be a string")

    request, had_control_chars, truncated = sanitize_text(raw_request)
    if not request:
        return {
            "goal": "",
            "mode": "answer",
            "read_only": True,
            "risk": "low",
            "needs_clarification": True,
            "ambiguity_reasons": ["empty_request"],
            "questions": ["What concrete outcome or change would you like me to work on?"],
            "facts": [],
            "assumptions": [],
            "unknowns": ["No task description was provided."],
            "safety_flags": ["empty_input"],
            "referenced_paths": [],
            "input_sanitized": had_control_chars,
            "input_truncated": truncated,
        }

    lower = request.lower()

    # Determine mode: leading question words only select `answer` when not an imperative ("Do not ...")
    # or explicit non-answer workflow verb.
    mode = "implement"
    is_leading_question = (
        bool(re.search(r"^(?:what|why|when|where|who|how|is|are|can|does|do)\b", lower))
        and not bool(re.search(r"^do\s+not\b", lower))
    )
    if is_leading_question and not re.search(
        r"\b(?:add|build|create|implement|fix|refactor|delete|migrate|write|update|review|audit|inspect|research|explore|investigate)\b",
        lower,
    ):
        mode = "answer"
    else:
        for candidate_mode, patterns in _MODE_RULES:
            if candidate_mode == "answer":
                continue
            if any(re.search(pat, lower, flags=re.IGNORECASE) for pat in patterns):
                mode = candidate_mode
                break

    # Explicit user read-only constraint overrides mutation modes (unless security-review).
    explicit_read_only = bool(_READ_ONLY_OVERRIDE_RE.search(request))
    if explicit_read_only and mode not in {"answer", "research", "plan", "review", "security-review"}:
        mode = "review"

    # Safety flags
    safety_flags: list[str] = []
    if _match_any(_INJECTION_PATTERNS, request):
        safety_flags.append("untrusted_or_injection_pattern")
    if _match_any(_DESTRUCTIVE_PATTERNS, request):
        safety_flags.append("destructive_command_pattern")
    if had_control_chars:
        safety_flags.append("control_chars_stripped")
    if truncated:
        safety_flags.append("input_truncated")

    # Risk level
    high_hits = _match_any(_HIGH_RISK_PATTERNS, request, skip_negated=True)
    med_hits = _match_any(_MEDIUM_RISK_PATTERNS, request, skip_negated=True)
    if high_hits or "destructive_command_pattern" in safety_flags or "untrusted_or_injection_pattern" in safety_flags:
        risk = "high"
    elif med_hits or (context_files and len(context_files) >= 3):
        risk = "medium"
    else:
        risk = "low"

    # Referenced paths
    referenced_paths = sorted(set(_PATH_TOKEN_RE.findall(request)))
    if context_files:
        referenced_paths = sorted(set(referenced_paths) | set(context_files))

    # Ambiguity detection
    words = request.split()
    ambiguity_reasons: list[str] = []
    questions: list[str] = []

    if _CONFLICT_OR_REGOAL_RE.search(request):
        ambiguity_reasons.append("conflicting_or_changed_goal")
        questions.append("Your request changes or conflicts with an earlier instruction — please confirm the single active goal and preserved constraints.")

    if len(words) < 4 and mode != "answer":
        ambiguity_reasons.append("underspecified_short_request")
        questions.append("Which files, components, or behaviors should change, and what counts as done?")

    if _match_any(_AMBIGUOUS_PHRASES, request):
        ambiguity_reasons.append("vague_outcome_phrase")
        questions.append("What specific measurable result or acceptance criterion defines success?")

    if mode in {"implement", "debug", "migration"} and not referenced_paths and len(words) < 10:
        ambiguity_reasons.append("missing_target_scope")
        questions.append("Which target file(s), module, or endpoint are in scope?")

    if mode == "implement" and re.search(r"\b(?:api|endpoint|ui|dashboard|app|system)\b", lower) and len(words) < 12:
        ambiguity_reasons.append("missing_contract_details")
        questions.append("Are there required input/output contracts, compatibility constraints, or non-goals?")

    if risk == "high" and mode in {"implement", "migration"} and not re.search(r"\bconfirm(?:ed)?\b|\bapproved?\b", lower):
        questions.append("This looks high-risk (data, auth, secrets, deploy, or destructive action). Please confirm scope and rollback expectations before mutating.")

    # Separate facts, assumptions, unknowns
    facts = [f"User request received ({len(words)} words)."]
    if explicit_read_only:
        facts.append("User explicitly requested no file modifications (read-only constraint).")
    if _SMALLER_SCOPE_RE.search(request):
        facts.append("User explicitly requested a smaller/minimal solution.")
    if context_files:
        facts.append(f"Caller provided {len(context_files)} target path(s).")
    if safety_flags:
        facts.append(f"Safety heuristics flagged: {', '.join(safety_flags)}.")

    assumptions: list[str] = []
    if mode not in {"answer", "research", "plan", "review", "security-review"}:
        assumptions.append("Changes should stay minimal and preserve existing behavior outside requested scope.")
    else:
        assumptions.append("Request is read-only unless mutation is explicitly requested.")

    unknowns: list[str] = []
    if not referenced_paths and mode != "answer":
        unknowns.append("Exact target files and existing test suite locations are not yet inspected.")
    if mode == "debug":
        unknowns.append("Reproduction command and root cause are not yet verified.")
    if ambiguity_reasons:
        unknowns.append(f"Ambiguity signals detected: {', '.join(ambiguity_reasons)}.")
    if risk == "high":
        unknowns.append("User confirmation for high-risk or irreversible changes has not been recorded.")

    # Deduplicate questions while preserving order
    deduped_questions = list(dict.fromkeys(questions))[:4]
    read_only = mode in {"answer", "research", "plan", "review", "security-review"}

    return {
        "goal": request,
        "mode": mode,
        "read_only": read_only,
        "risk": risk,
        "needs_clarification": bool(ambiguity_reasons),
        "ambiguity_reasons": ambiguity_reasons,
        "questions": deduped_questions,
        "facts": facts,
        "assumptions": assumptions,
        "unknowns": unknowns,
        "safety_flags": safety_flags,
        "referenced_paths": referenced_paths,
        "input_sanitized": had_control_chars,
        "input_truncated": truncated,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze task intent, ambiguity, risk, and safety signals.")
    parser.add_argument("--request", required=True, help="Task request text.")
    parser.add_argument("--files", nargs="*", default=[], help="Optional known target file paths.")
    args = parser.parse_args(argv)

    result = analyze_intent(args.request, context_files=args.files)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
