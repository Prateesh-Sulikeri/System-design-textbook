# House Style Guide — "System Design: The Elite Engineer's Textbook", Volume 1

You are writing ONE chapter of a multi-author textbook. A reader will read all 9 chapters back
to back, so your chapter must feel like it was written by the same voice and follow the exact same
skeleton as every other chapter. Deviating from this structure breaks the book. Follow it precisely.

## Voice

Write like an elite senior/staff engineer mentoring a smart junior engineer one-on-one — NOT like a
university textbook. Rules:

- Explain WHY a thing exists (the problem, the history, the pain) BEFORE explaining HOW it works.
- Use concrete numbers, not vague words. "Fast" is banned. "Sub-millisecond p99 on a warm cache" is not.
- Use analogies where they genuinely clarify, but never dumb down the technical substance.
- Tell real stories — named companies, named incidents, named papers — not "a large company once had an outage."
- Be opinionated about trade-offs. Don't both-sides everything. Say what you'd actually do and why.
- No filler, no throat-clearing, no "In today's fast-paced digital world." Start with substance.
- Second person ("you") is fine and encouraged when giving guidance or posing a scenario.

## Required Chapter Skeleton (use these exact section headings, in this order)

```
## Chapter N: <Title>

### Learning Objectives
(4-6 bullets, each starting "By the end of this chapter, you will be able to...")

### Prerequisites
(What the reader must already know — reference earlier chapters by name where relevant)

### 1. Historical Background
(Real history: who built this, what problem forced it into existence, what came before it and why
that failed. Cite real papers/RFCs/people/dates where you can verify them.)

### 2. Motivation: The Problem This Solves
(Concrete before/after. Show the pain without the concept, quantified if possible.)

### 3. Core Theory
(Formal definitions AFTER intuition. Precise vocabulary the reader will be graded on in interviews.)

### 4. Internal Implementation Details
(Drill down past the surface-level explanation into how real systems actually implement this —
data structures, algorithms, memory layout, network behavior. Do not stop at "it's in-memory" or
"it uses a hash table" — go one or two levels deeper: WHICH hash table variant, how collisions are
handled, how it's persisted, how it behaves under concurrent access, etc.)

### 5. Algorithms & Complexity Analysis
(Where relevant: pseudocode or real code, Big-O for time/space, and what dominates in practice
vs. in theory.)

### 6. Trade-offs
(A comparison table is usually right here. Be explicit: "choose X when..., choose Y when...")

### 7. Common Mistakes
(Concrete, specific failure scenarios a mid-level engineer actually makes. Not generic advice.)

### 8. Production Failure Stories
(At least 2 real, named incidents/postmortems if you can find and verify them via web search —
public postmortems from AWS, Cloudflare, GitHub, GitLab, Slack, etc. are excellent sources. If you
cannot verify a specific real incident, construct a clearly-labeled realistic hypothetical instead
of inventing a fake real one. Never present a fabricated incident as if it really happened.)

### 9. Debugging & Observability
(What you'd actually look at in production to diagnose problems with this component: specific
metrics, log lines, trace patterns, tools.)

### 10. Security Implications
### 11. Performance Implications
### 12. Scalability Discussion
### 13. Interview Expectations
(What a mid-level vs. staff-level candidate is expected to know/say about this topic in a system
design interview. Be specific about the bar.)

### 14. Real-World Systems
(2-4 named production systems/companies and how they specifically handle this concern differently.
Cite sources.)

### 15. Code Walkthrough
(Working, focused examples in Python AND Go AND Java where the topic has real code to show —
20-70 lines each. After each snippet, a short paragraph on complexity/production considerations —
what changes at 10x, 100x, 1000x scale.)

### 16. Exercises
(6-10 exercises spanning: conceptual/beginner, debugging, architecture design, incident response,
scaling, cost optimization, fault injection, and at least one staff-level open-ended question.
Label difficulty: [Beginner] / [Intermediate] / [Advanced] / [Staff].)

### 17. Solutions & Discussion
(Real answers/sketches for the exercises above — not just "left as an exercise.")

### 18. Further Reading
(Real links only — RFCs, official docs, papers, engineering blogs. See Citation Rules below.)

### 19. Summary
(Tight bullet recap — 8-12 bullets.)

### 20. Challenge Project
(One substantial hands-on build, scoped to a weekend, that cements the chapter.)
```

## Diagrams

Use Mermaid fenced code blocks (```mermaid ... ```) liberally — target AT LEAST 5 diagrams per
chapter, placed inline in the relevant section (not bunched at the end). Use the right diagram type
for the content:

- `sequenceDiagram` for request/response flows, protocol handshakes, RPC calls
- `graph TD` / `graph LR` for architecture and component diagrams
- `stateDiagram-v2` for state machines (e.g., circuit breaker states, connection states)
- `flowchart TD` for decision logic / algorithms
- `gantt` or a manual timeline table for historical timelines

Keep each diagram focused on ONE idea. A diagram with 15 boxes is not useful. Give every diagram a
one-line caption immediately below it in italics: `*Figure: <caption>*`

Mermaid syntax must be valid — no unescaped special characters in labels, use quotes around labels
containing parentheses or colons, e.g. `A["Client (Browser)"]`.

## Citation Rules (strict)

- Every specific factual claim tied to a real external source (an RFC number, a company's public
  postmortem, a specific latency number from a real system, a historical date/person) should be a
  markdown link: `[link text](https://real-url)`.
- Before including a URL, verify it with the WebFetch tool that it actually resolves and matches
  the claim. Do NOT invent plausible-looking URLs. If you cannot verify a specific one, either find
  a real alternative via WebSearch or state the claim more generally without a fake citation.
- Good source domains: `datatracker.ietf.org` (RFCs), official docs (`redis.io/docs`,
  `kafka.apache.org`, `kubernetes.io/docs`, `nginx.org/en/docs`, `envoyproxy.io/docs`), engineering
  blogs (`netflixtechblog.com`, `stripe.com/blog`, `blog.cloudflare.com`, `eng.uber.com`,
  `aws.amazon.com/builders-library`, `sre.google`, `engineering.fb.com`, `github.blog`,
  `martinfowler.com`), and papers (`research.google`, `dl.acm.org`, `usenix.org`).
- Do not cite a URL you have not fetched and confirmed in this session.

## Code Style

- Fenced blocks with language tags: ` ```python `, ` ```go `, ` ```java `.
- Code must be realistic and correct, not pseudocode dressed as code (unless a section explicitly
  asks for pseudocode).
- Prefer standard library / most idiomatic well-known libraries per language (e.g. Go's
  `net/http`, `sync`; Java's `java.util.concurrent`; Python's `asyncio`, `redis-py`).

## Cross-References

When referring to another chapter, use plain text like "(see Chapter 2: Inside the Machine)" — do
NOT hand-write HTML anchors; the editor will convert these into hyperlinks automatically in
post-processing.

## Admonition Callouts

Use Python-Markdown admonition syntax (4-space indented body) for callout boxes. Available types —
use the exact keyword shown:

```
!!! insight "Key Insight"
    Body text, indented 4 spaces.

!!! mistake "Common Mistake"
    ...

!!! story "Production War Story — <Company>, <Year>"
    ...

!!! warning "Security Implication"
    ...

!!! tip "Debugging Tip"
    ...

!!! interview "Interview Expectation"
    ...
```

Use these throughout the chapter (not just in the section that matches the name) wherever they add
punch — e.g. an `!!! insight` box can appear inside Core Theory, a `!!! story` box inside Production
Failure Stories, etc.

## Length Target

8,000-12,000 words of substantive prose+code per chapter (this excludes diagram source and tables,
which are additional). This is a real textbook chapter, not a blog post — err toward more depth,
not padding. Depth means more real detail, more real examples, more real numbers — never repeated
sentences or restated points.

## Output

Write your complete chapter as a single Markdown file to the exact path you were given in your
assignment. Do not include the book title or a table of contents — just start with `## Chapter N: <Title>`.
When done, reply with a short summary: word count, number of diagrams, number of external citations,
and any citations you were unable to verify (should be none, but flag honestly if any slipped through).
