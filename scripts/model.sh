#!/usr/bin/bash

set -e 

MODEL="$1"

shift 

PROMPT="$*"

ollama run "$MODEL" "$PROMPT" 