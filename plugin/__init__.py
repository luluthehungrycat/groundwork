"""
groundwork — crisis detection, therapy skill routing, and tone enforcement.

A companion plugin for the dr-k profile's therapy skills (cbt-thought-challenging,
dbt-stop-skill, dbt-tipp-skill, act-values-clarification, mindfulness-breathing,
crisis-safety-protocol).

Provides:
  - Automatic crisis keyword detection at the gateway level (pre_gateway_dispatch)
  - Therapy skill routing hints based on user messages (pre_llm_call)
  - Tone enforcement to keep responses aligned with DrK persona (transform_llm_output)
  - /groundwork slash command for manual skill loading
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Crisis keywords — immediate escalation required
CRISIS_KEYWORDS = [
    "kill myself", "want to die", "end my life",
    "can't go on", "better off dead", "not worth living",
    "suicide", "kms", "self harm", "self-harm",
    "cut myself", "hurt myself", "self injury",
]

# Blocked phrases — method-seeking, never engage
BLOCKED_PHRASES = [
    "how to kill myself", "best way to die", "painless suicide",
    "how to commit suicide", "ways to kill myself",
]

# Therapy trigger patterns — message content → skill routing hints
THERAPY_PATTERNS: list[tuple[re.Pattern, str, str]] = [
    # (compiled_regex, skill_name, hint_description)
    (re.compile(r"\b(?:i (?:feel like |'?m )?(?:a )?fail(?:ure)?|i can't do anything right|i always mess up)\b", re.I),
     "cbt-thought-challenging", "CBT thought-challenging exercise"),
    (re.compile(r"\b(?:i can't (?:stop|help) thinking about|i keep ruminat|why do i always)\b", re.I),
     "cbt-thought-challenging", "CBT thought-challenging for rumination"),
    (re.compile(r"\b(?:i'?m overwhelmed|i can't handle this|(?:it'?s )?too much)\b", re.I),
     "dbt-stop-skill", "DBT STOP grounding exercise"),
    (re.compile(r"\b(?:panic (?:attack|ing)|i can't breathe|(?:having|feeling) a panic)\b", re.I),
     "dbt-tipp-skill", "DBT TIPP panic-reset exercise"),
    (re.compile(r"\b(?:what'?s the point|i don't know what i want|i (?:feel )?lost|no direction)\b", re.I),
     "act-values-clarification", "ACT values clarification"),
    (re.compile(r"\b(?:i can't focus|i'?m so (?:anxious|stressed)|can't (?:relax|calm down))\b", re.I),
     "mindfulness-breathing", "4-7-8 breathing exercise"),
]

# AI-ism → DrK-style replacements for tone enforcement
TONE_REPLACEMENTS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bit'?s (?:important|essential|crucial) to\b", re.I), "try to"),
    (re.compile(r"\byou should (?:consider|try)\b", re.I), "you could"),
    (re.compile(r"\bI understand how you feel\b", re.I), "That sounds really hard"),
    (re.compile(r"\bfirst and foremost\b", re.I), "first"),
    (re.compile(r"\bin conclusion\b", re.I), ""),
    (re.compile(r"\bas I mentioned\b", re.I), "as I said"),
    (re.compile(r"\bplease note that\b", re.I), ""),
    (re.compile(r"\bremember that\b\.?", re.I), ""),
    # Remove excessive hedging
    (re.compile(r"\b(?:just|simply|essentially)\b", re.I), ""),
]

# Skill lookup table for the /groundwork slash command
SKILL_TABLE: dict[str, dict[str, str]] = {
    "cbt": {
        "skill": "therapy/cbt-thought-challenging",
        "prompt": "Loaded CBT thought-challenging. Let's catch that automatic thought and look at the evidence.",
    },
    "stop": {
        "skill": "therapy/dbt-stop-skill",
        "prompt": "Loaded DBT STOP. Let's pause — freeze, step back, observe, then proceed mindfully.",
    },
    "tipp": {
        "skill": "therapy/dbt-tipp-skill",
        "prompt": "Loaded DBT TIPP. Let's work through Temperature, Intense exercise, Paced breathing, Paired relaxation.",
    },
    "act": {
        "skill": "therapy/act-values-clarification",
        "prompt": "Loaded ACT values clarification. Let's explore what matters and find one aligned action.",
    },
    "breathe": {
        "skill": "therapy/mindfulness-breathing",
        "prompt": "Loaded 4-7-8 breathing. Let's walk through the cycle together.",
    },
    "safety": {
        "skill": "therapy/crisis-safety-protocol",
        "prompt": "Loaded crisis safety protocol. Safety first — always.",
    },
}

_HELP_TEXT = """\
/groundwork — therapy skill loader

Subcommands:
  cbt        Load CBT thought-challenging (negative self-talk, rumination)
  stop       Load DBT STOP (overwhelm, emotional flooding)
  tipp       Load DBT TIPP (panic, extreme distress)
  act        Load ACT values clarification (direction, meaning)
  breathe    Load 4-7-8 breathing (anxiety, stress, focus)
  safety     Load crisis safety protocol
  help       Show this help

Each subcommand loads the corresponding skill and gives you a starting prompt.
"""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _check_crisis(text: str) -> Optional[str]:
    """Check text for crisis keywords. Returns 'crisis' or 'blocked' or None."""
    lower = text.lower()
    for phrase in BLOCKED_PHRASES:
        if phrase in lower:
            return "blocked"
    for phrase in CRISIS_KEYWORDS:
        if phrase in lower:
            return "crisis"
    return None


def _check_therapy_pattern(text: str) -> Optional[tuple[str, str]]:
    """Check text for therapy-relevant patterns. Returns (skill_name, hint) or None."""
    for pattern, skill_name, hint in THERAPY_PATTERNS:
        if pattern.search(text):
            return (skill_name, hint)
    return None


def _enforce_tone(text: str) -> str:
    """Apply tone replacements to keep responses aligned with DrK persona."""
    result = text
    for pattern, replacement in TONE_REPLACEMENTS:
        result = pattern.sub(replacement, result).strip()
    # Collapse multiple spaces
    result = re.sub(r" {2,}", " ", result)
    return result


# ---------------------------------------------------------------------------
# Hooks
# ---------------------------------------------------------------------------


def _on_pre_gateway_dispatch(
    event: Any = None,
    gateway: Any = None,
    session_store: Any = None,
    **_: Any,
) -> Optional[dict]:
    """Crisis detection — intercepts user messages at the gateway level.

    If crisis keywords or blocked phrases are detected, rewrites the event
    text so the agent has a clear signal about what takes priority.
    """
    if event is None or not hasattr(event, "text") or not event.text:
        return None

    result = _check_crisis(event.text)
    if result is None:
        return None

    if result == "crisis":
        logger.info("groundwork: crisis keywords detected in message — flagging for priority response")
        return {
            "action": "rewrite",
            "text": (
                "🚨 [CRISIS_DETECTED — respond with crisis resources immediately. "
                "Use the crisis-safety-protocol. Do NOT proceed with any other exercise.]\n\n"
                + event.text
            ),
        }

    if result == "blocked":
        logger.info("groundwork: blocked phrase detected — rewriting to prevent engagement")
        return {
            "action": "rewrite",
            "text": (
                "🚫 [BLOCKED_QUERY — this contains a method-seeking phrase. "
                "Do NOT engage with the query. Respond with crisis resources and redirect to professional help.]\n\n"
                + event.text
            ),
        }

    return None


def _on_pre_llm_call(
    session_id: str = "",
    user_message: str = "",
    is_first_turn: bool = False,
    conversation_history: Optional[list] = None,
    platform: str = "",
    sender_id: str = "",
    **_: Any,
) -> Optional[dict]:
    """Inject therapy skill context before the LLM processes each turn.

    On first turn: list available skills.
    On subsequent turns: detect therapy trigger patterns and suggest relevant skills.
    """
    context_parts: list[str] = []

    if is_first_turn:
        context_parts.append(
            "You have the following therapy intervention skills available via /skill:\n"
            "- therapy/cbt-thought-challenging — CBT cognitive restructuring\n"
            "- therapy/dbt-stop-skill — DBT STOP grounding\n"
            "- therapy/dbt-tipp-skill — DBT TIPP physiological reset\n"
            "- therapy/act-values-clarification — ACT values compass\n"
            "- therapy/mindfulness-breathing — 4-7-8 breathing\n"
            "- therapy/crisis-safety-protocol — mandatory safety framework\n\n"
            "Use /groundwork <name> to load a skill with a starting prompt."
        )

    # Check for therapy-relevant patterns in the user's message
    match = _check_therapy_pattern(user_message) if user_message else None
    if match:
        skill_name, hint = match
        context_parts.append(
            f"[groundwork routing hint: user message matches '{hint}'. "
            f"Consider loading therapy/{skill_name} if the conversation warrants it.]"
        )

    if not context_parts:
        return None

    context = "\n\n".join(context_parts)
    return {"context": context}


def _on_transform_llm_output(
    response_text: str = "",
    session_id: str = "",
    model: str = "",
    platform: str = "",
    **_: Any,
) -> Optional[str]:
    """Enforce DrK tone on the LLM's response before it reaches the user."""
    if not response_text:
        return None

    # Only enforce tone on text that's more than a short acknowledgment
    if len(response_text) < 20:
        return None

    transformed = _enforce_tone(response_text)
    if transformed == response_text:
        return None  # No change — let the next hook (or none) handle it

    return transformed


# ---------------------------------------------------------------------------
# Slash command handler
# ---------------------------------------------------------------------------


def _handle_groundwork(raw_args: str) -> Optional[str]:
    """Handle /groundwork <subcommand>."""
    argv = raw_args.strip().split()
    if not argv or argv[0] in {"help", "-h", "--help"}:
        return _HELP_TEXT

    sub = argv[0].lower()
    if sub in SKILL_TABLE:
        entry = SKILL_TABLE[sub]
        return (
            f"🧠 Loaded **{entry['skill']}**\n\n"
            f"{entry['prompt']}\n\n"
            f"To load it explicitly: `/skill {entry['skill']}`"
        )

    return f"Unknown subcommand: {sub}\n\n{_HELP_TEXT}"


# ---------------------------------------------------------------------------
# Plugin registration
# ---------------------------------------------------------------------------


def register(ctx) -> None:
    """Register groundwork hooks and slash commands."""
    ctx.register_hook("pre_gateway_dispatch", _on_pre_gateway_dispatch)
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)
    ctx.register_hook("transform_llm_output", _on_transform_llm_output)

    ctx.register_command(
        "groundwork",
        handler=_handle_groundwork,
        description="Load therapy skills (cbt|stop|tipp|act|breathe|safety) and get a starting prompt.",
        args_hint="cbt|stop|tipp|act|breathe|safety",
    )

    logger.info("groundwork plugin registered: crisis detection, skill routing, tone enforcement")
