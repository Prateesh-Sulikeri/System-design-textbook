# System Design Textbook

This repository generates a comprehensive System Design textbook.

## Architecture

Claude Sonnet is the project orchestrator.

Specialized agents are responsible for:

- Research
- Technical reasoning
- Draft writing
- Proofreading
- Diagram generation
- Bibliography
- Checkpointing

## Rules

- Never invent citations.
- Prefer official documentation.
- Prefer RFCs.
- Prefer engineering blogs.
- Every completed task must be written to disk.
- Never overwrite work.
- Use separate folders:
  - research/
  - analysis/
  - drafts/
  - chapters/
- Every chapter must have corresponding research and analysis.
- Every generated artifact should be committed before moving to the next stage.


## Available models &  Their roles:
- Claude Sonnet: Primiary Orchestrator, Project Manager
- Haiku: Research and Final Draft composer
- deepseek-r1: Technical Analysis
- gemma4:latest: Educational Draft 

**REFER ARCHITECTURE.md for the details on the roles of each of the agent**