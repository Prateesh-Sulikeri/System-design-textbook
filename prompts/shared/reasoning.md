This is a **text template**, not a tool-using agent brief. The `reasoner` agent fills in the
placeholder below with real content and passes the whole thing as a single prompt string to the
local `deepseek-r1` model via `scripts/model.sh` (`ollama run deepseek-r1 "..."`). deepseek-r1
has no file access and no web access — everything it needs must be inlined into this prompt.

## Prompt template (fill in `<<<RESEARCH_CONTENT>>>` and send verbatim)

```
You are the Technical Analysis stage of a system design textbook's writing pipeline. You are
given one chapter topic's research notes below. Your job is NOT to write chapter prose — it is
to reason carefully about the research and produce a technical analysis that the next stage
(an educational-draft writer) will build on.

Do the following, in order:

1. Identify any gaps: important sub-topics a reader would need that the research doesn't cover.
2. Identify any contradictions or inconsistencies within the research notes.
3. Identify where the research is shallow and needs another level of depth (e.g. it says "uses
   a hash table" but doesn't say which variant, or "it's fast" without a real number).
4. Work through any algorithms, complexity analysis, or trade-off comparisons implied by the
   research — show your reasoning, not just conclusions.
5. Flag anything that looks like it might be wrong or unverifiable, so the writer stage treats
   it with appropriate caution instead of asserting it as fact.

Do not introduce new factual claims that aren't grounded in the research below or standard,
well-known technical reasoning (e.g. Big-O analysis, standard algorithm behavior) — you have no
way to verify a fact you invent here.

RESEARCH NOTES:
<<<RESEARCH_CONTENT>>>

Respond with your analysis under these exact headings:

# Gaps Identified
# Contradictions or Inconsistencies
# Depth Needed
# Worked Reasoning (algorithms, complexity, trade-offs)
# Confidence Flags
```

## Output format (the `reasoner` agent wraps deepseek-r1's raw response in this frontmatter)

```
---
title: <chapter title>
topic: <topic-slug>
generated_by: reasoner
model: deepseek-r1
stage: analysis
status: complete
created: <today's date, YYYY-MM-DD>
---
```

...followed by deepseek-r1's response verbatim, under the five headings above.

Write to: `research/analysis/<topic-slug>.md`

## Rules

- The `reasoner` agent must not edit deepseek-r1's actual reasoning content — only add the
  frontmatter wrapper.
- If deepseek-r1's response is empty, truncated, or doesn't follow the five headings, retry the
  model call once before reporting failure upstream.

## Things to avoid

- Avoid letting the model speculate as if it had done its own research — it hasn't; it only has
  what's in `<<<RESEARCH_CONTENT>>>`.
- Avoid non-credible reasoning shortcuts (e.g. "X is generally considered best practice" without
  the specific reasoning behind it).
