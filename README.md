# Groundwork

Crisis detection, therapy skill routing, and tone enforcement — a Hermes Agent plugin and companion skills for emotionally supportive conversations.

**Not affiliated with, endorsed by, or named after any real person.** The "Dr. K" name exists only as a local Hermes Agent profile persona, not in this repository.

## What's Inside

```
groundwork/
├── plugin/                  # Hermes Agent plugin
│   ├── plugin.yaml          # Manifest — declares hooks used
│   └── __init__.py          # Crisis detection, skill routing, tone enforcement
└── skills/                  # Loadable Hermes Agent skills (SKILL.md format)
    ├── cbt-thought-challenging/   # CBT cognitive restructuring (6 steps)
    ├── dbt-stop-skill/            # DBT STOP grounding (distress tolerance)
    ├── dbt-tipp-skill/            # DBT TIPP physiological reset (panic)
    ├── act-values-clarification/  # ACT values compass exercise
    ├── mindfulness-breathing/     # 4-7-8 breathing + variations
    └── crisis-safety-protocol/    # Mandatory safety framework
```

## Plugin: How It Works

| Layer | Mechanism | What it does |
|-------|-----------|-------------|
| 🛡️ Safety | `pre_gateway_dispatch` hook | Scans every incoming message for crisis keywords. Rewrites text with a `🚨 [CRISIS_DETECTED]` flag so the agent prioritises crisis response. |
| 🎯 Routing | `pre_llm_call` hook | Injects therapy skill context into each LLM turn. First turn: lists available skills. Every turn: detects trigger patterns (e.g. "I'm overwhelmed" → hints DBT STOP). |
| 🗣️ Tone | `transform_llm_output` hook | Strips AI-isms ("it's important to" → "try to", "I understand" → "That sounds really hard"). |
| 🎛️ Slash | `/groundwork` command | `cbt`, `stop`, `tipp`, `act`, `breathe`, `safety` — each loads the corresponding skill with a starting prompt. |

## Installation

### 1. Install the plugin

```bash
# For a profile-specific install (recommended):
mkdir -p ~/.hermes/profiles/<profile>/plugins/groundwork
cp plugin/plugin.yaml ~/.hermes/profiles/<profile>/plugins/groundwork/
cp plugin/__init__.py ~/.hermes/profiles/<profile>/plugins/groundwork/

# For a global install (all profiles):
mkdir -p ~/.hermes/plugins/groundwork
cp plugin/plugin.yaml ~/.hermes/plugins/groundwork/
cp plugin/__init__.py ~/.hermes/plugins/groundwork/
```

### 2. Enable the plugin

In your profile's `config.yaml`:

```yaml
plugins:
  enabled:
    - groundwork
```

### 3. Install the skills

```bash
hermes skills install skills/cbt-thought-challenging/SKILL.md --name cbt-thought-challenging
hermes skills install skills/dbt-stop-skill/SKILL.md --name dbt-stop-skill
hermes skills install skills/dbt-tipp-skill/SKILL.md --name dbt-tipp-skill
hermes skills install skills/act-values-clarification/SKILL.md --name act-values-clarification
hermes skills install skills/mindfulness-breathing/SKILL.md --name mindfulness-breathing
hermes skills install skills/crisis-safety-protocol/SKILL.md --name crisis-safety-protocol
```

Alternatively, copy them directly into `~/.hermes/profiles/<profile>/skills/therapy/<name>/SKILL.md`.

### 4. Restart the gateway

```bash
hermes gateway restart
# or /restart in a messaging platform chat
```

## Requirements

- Hermes Agent (Nous Research) — any recent version
- Python 3.11+
- No additional Python packages required

## Usage

- **`/groundwork help`** — shows subcommands
- **`/groundwork cbt`** — load CBT thought-challenging
- **`/groundwork stop`** — load DBT STOP
- **`/groundwork tipp`** — load DBT TIPP
- **`/groundwork act`** — load ACT values clarification
- **`/groundwork breathe`** — load 4-7-8 breathing
- **`/groundwork safety`** — load crisis safety protocol

Crisis keywords are detected automatically — no command needed.

## Safety Notes

- **This is not therapy.** The plugin and skills provide psychoeducation and coping-skills guidance, not clinical treatment.
- Crisis detection intercepts keywords at the gateway level and redirects to hotline resources.
- Blocked phrases (method-seeking queries) are never engaged — redirected to professional help.
- The skills include explicit escalation triggers and medical/ethical boundaries.

## License

MIT — see [LICENSE](LICENSE).
