#!/usr/bin/bash
#
# Invokes a local Ollama model and prints its raw text response to stdout.
#
# NOTE: this deliberately calls Ollama's HTTP API (POST /api/generate,
# stream:false) rather than the `ollama run` interactive CLI. `ollama run`
# renders its output with a live spinner and cursor-repositioning ANSI
# sequences meant for a real TTY; when its stdout is captured
# programmatically (e.g. by an agent's Bash tool) those control sequences
# and mid-token self-correction redraws get written to disk as literal
# text, corrupting the output with duplicated word fragments and collapsed
# line breaks. The HTTP API returns the same generation as clean,
# structured JSON with no rendering artifacts.

set -euo pipefail

MODEL="$1"
shift
PROMPT="$*"

PAYLOAD="$(python3 -c '
import json, sys
print(json.dumps({"model": sys.argv[1], "prompt": sys.argv[2], "stream": False}))
' "$MODEL" "$PROMPT")"

curl -s http://localhost:11434/api/generate -d "$PAYLOAD" | python3 -c '
import json, sys
data = json.load(sys.stdin)
if "error" in data:
    sys.stderr.write("ollama API error: " + data["error"] + "\n")
    sys.exit(1)
sys.stdout.write(data.get("response", ""))
'
