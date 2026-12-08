# RAG verification

The full browser run passes live trade analysis, live trade suggestions, source
display, and the unreachable-Ollama error state using the installed `llama3.2:1b`
model. Screenshots and API logs are retained beside this review.

The independent [corpus audit](../2026-12-08-rag/rag-checks.json) verifies all
3,110 persisted documents and their metadata against SQLite. It checks semantic
candidate filtering, owned picks, server asset resolution, and evidence inclusion
in prompts for all 32 teams. Rebuilding unchanged data reuses the active index.
Automated tests cover stale and missing indexes, modified evidence, failed
rebuilds, duplicate and foreign assets, and source delivery before model output.

Manual review distinguishes RAG correctness from generation quality. The source
panel supplies the correct Aamaris Brown cap hit and current team cap figures.
The displayed recap correctly sends Brown and Detroit's first-round pick to
Denver, with nothing returned. The small model nevertheless calls the proposal
acceptable, confuses pick points with financial costs, and invents player talent.
These prose errors persist despite correct retrieval and prompt evidence. They
are recorded as model-generation limitations, per the user's requested scope.

All 55 automated tests pass and the production build succeeds. Lint exits
successfully with two existing state-in-effect warnings in TeamPanel.jsx.
