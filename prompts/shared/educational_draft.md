This is a **text template**, not a tool-using agent brief. The `educator` agent fills in the
placeholder below with real content and passes the whole thing as a single prompt string to
the local `gemma4:latest` model via `scripts/model.sh` (`ollama run gemma4:latest "..."`).
gemma4 has no file access and no web access — everything it needs must be inlined here.

Per `ARCHITECTURE.md`, this stage reads **only** the researcher's output — it runs in parallel
with the `reasoner`/deepseek-r1 stage, not after it, so no analysis content is available yet.

## Prompt template (fill in the placeholder and send verbatim)

```
You are the Educational Draft stage of a system design textbook's writing pipeline. You are
given research notes and a technical analysis for one chapter topic below. Your job is to write
a first-pass pedagogical draft — not the final polished chapter, just a strong educational
scaffold the final composer will refine.

Voice: an elite senior/staff engineer mentoring a smart junior engineer one-on-one. Intuition
and motivation BEFORE formal definitions. WHY before HOW. Concrete numbers and concrete
examples, not vague words like "fast" or "scalable." Use an analogy where it genuinely clarifies
something, but never dumb down the technical substance.

Structure your draft around:
1. Why this concept exists — what problem forced it into being (use the research's historical
   background if present).
2. The problem in concrete terms — what breaks or hurts without this concept.
3. The core idea, explained simply first, then precisely.
4. At least one worked example with real numbers.
5. The most important trade-off(s) and common mistakes a mid-level engineer makes here.

Ground every claim in the research given below. Do not invent facts, statistics, or citations
that aren't already present in the material you were given — if you want to make a claim the
source material doesn't support, phrase it as a general explanation of the mechanism instead of
a specific unverified fact.

RESEARCH NOTES:
<<<RESEARCH_CONTENT>>>

Write your draft now, in flowing prose (not just bullet points), long enough to meaningfully
cover the topic (aim for 1,500-3,000 words — this is a scaffold, not the final 8,000+ word
chapter).
```

## Output format (the `educator` agent wraps gemma4's raw response in this frontmatter)

```
---
title: <chapter title>
topic: <topic-slug>
generated_by: educator
model: gemma4:latest
stage: draft
status: complete
created: <today's date, YYYY-MM-DD>
---
```

...followed by gemma4's response verbatim.

Write to: `research/drafts/<topic-slug>.md`

## Rules

- The `educator` agent must not edit gemma4's actual draft content — only add the frontmatter
  wrapper.
- If gemma4's response is empty or clearly truncated, retry the model call once before
  reporting failure upstream.
- This draft does not need to follow the Main Textbook's chapter skeleton or Important Notes'
  skeleton — that transformation happens in the next stage (`writer` or `notes-writer`,
  whichever reads this file downstream; you don't need to know or care which one).

## Things to avoid

- Avoid inventing citations, company names, or incident stories not present in the research —
  that fabrication risk is exactly why this stage is fed verified material instead of being
  asked to research on its own.
- Avoid generic "best practices" language with no grounding in the given material.
