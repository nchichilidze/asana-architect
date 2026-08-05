# Asana Architect

**Describe your practice. Asana Architect builds the sequence.**

Agent-assisted yoga sequence CLI (and chat UI): natural-language prompts → structured intent → graph-constrained sequence generation (Python, SQLite, Ollama).

## Why this exists

You can't transition from any yoga pose to any other. Asana Architect models poses as a **directed graph** and builds only valid sequences. An LLM (or offline heuristic) turns a prompt like *"45 minute backbend flow"* into structured constraints; a deterministic engine walks the graph.

## Quick start

Requires Python 3.11+.

```bash
git clone <your-repo-url> asana-architect
cd asana-architect

python3.12 -m venv .venv   # or python3 -m venv .venv if 3.11+
source .venv/bin/activate
pip install -e ".[dev]"
asana-architect seed
```

### Chat UI

```bash
asana-architect serve
# open http://127.0.0.1:8000
# type a prompt, press Enter
```

Or:

```bash
uvicorn asana_architect.web.app:app --reload
```

### Optional: Ollama (local LLM)

Without Ollama, `generate` uses a built-in heuristic intent parser. For the LLM path:

```bash
brew install ollama
ollama serve                 # leave running in another terminal
ollama pull llama3.1:8b
```

`generate` auto-detects Ollama. Force a provider:

```bash
ASANA_ARCHITECT_LLM=heuristic asana-architect generate "..."
ASANA_ARCHITECT_LLM=ollama asana-architect generate "..."
```

## Usage

```bash
asana-architect poses
asana-architect transitions mountain_pose

# Structured build (no LLM)
asana-architect build --duration 30 --focus backbend

# Natural language → sequence
asana-architect generate "20 minute gentle flow with hip openers" --show-intent
asana-architect generate "45 minute flow focused on backbends, intermediate"
asana-architect generate "10 minute morning balance practice"

# Local chat UI
asana-architect serve --port 8000
```

### Example output

```text
# provider: ollama
# intent: {"target_duration_minutes":20,"focus_tags":["hip_opener"],"difficulty_max":2,...}
mountain_pose (55s) -> cat_cow (40s) -> childs_pose (55s) -> downward_dog (55s) ->
low_lunge (x2, 40s each) -> pigeon_prep (x2, 55s each) -> ... -> savasana (3m)
Total: 20m
```

## Architecture

```mermaid
flowchart LR
    Prompt[NL prompt] --> Parser[Intent parser]
    Parser --> Ollama[Ollama or heuristic]
    Parser --> Intent[FlowIntent JSON]
    Intent --> Engine[Flow engine]
    Graph[(SQLite pose graph)] --> Engine
    Engine --> Formatter[Sequence formatter]
    Formatter --> Out["mountain_pose (1m) -> ..."]
```

| Piece | Role |
|-------|------|
| **Pose graph** | 25 poses, ~70 directed transitions in SQLite |
| **Intent parser** | NL → `FlowIntent` (duration, focus tags, difficulty) |
| **Flow engine** | Greedy warm-up → main → cool-down walk; validates every edge |
| **Formatter** | Collapses repeats: `tree_pose (x3, 1m each)` |
| **Chat UI** | FastAPI page: prompt box → `POST /api/generate` → sequence on screen |

**Design choice:** the LLM never invents the sequence. It only extracts intent. The graph solver guarantees transitions are valid.

## Project layout

```text
asana_architect/
  cli.py              # Typer CLI
  service.py          # Shared generate pipeline
  models.py           # Pose, Transition
  flow_engine.py      # Graph walk
  formatter.py        # Pretty sequence string
  llm/                # Ollama + heuristic intent parsers
  seed/data.py        # Pose + transition seed
  web/                # FastAPI chat UI
tests/
```

## Tests

```bash
pytest -v
```

## Resume one-liner

> Built Asana Architect — an agent-assisted yoga sequence CLI: NL prompts → structured intent → graph-constrained sequence generation (Python, SQLite, Ollama).
