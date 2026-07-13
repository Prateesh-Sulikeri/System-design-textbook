# System Design Textbook

Autonomous, multi-agent pipeline that writes the textbook one chapter at a time.

## Models

| Model | Role |
|---|---|
| Claude Sonnet | Orchestrator (PM), Proofreader |
| Claude Haiku | Researcher, Writer, Diagramer, Checkpoint |
| deepseek-r1 (Ollama, local) | Technical analysis |
| gemma4:latest (Ollama, local) | Educational draft |

## Run it

Requires Ollama running locally with `deepseek-r1` and `gemma4:latest` pulled.

Invoke the `orchestrator` agent. It reads `ROADMAP.md`, picks the next non-`done` chapter, and
runs the pipeline for it.

## What to expect

- Processes **exactly one chapter**, then stops.
- Pipeline: `researcher` → (`reasoner` + `educator` in parallel) → `writer` → `proofreader` →
  `diagramer` → `checkpoint`.
- `checkpoint` commits the chapter and marks it `done` in `ROADMAP.md`.
- No auto-continue. Re-invoke to start the next chapter.

Details: `ARCHITECTURE.md` (pipeline/agents), `ROADMAP.md` (chapter status).
