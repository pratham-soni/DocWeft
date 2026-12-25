# Implementation decisions

- The session cap is four agents including the root. Root owns the plan and integration, and developer, tester and reviewer are separate workers.
- Ruling: DocWeft has no Git metadata. Isolate development in a temporary copy and track task evidence here instead of inventing commits or creating a repository.
- Ruling: entry point is the knowledge base view, with an anchor to the demo-inspired question/evidence panel. Citations reuse existing document routes and no separate question history is stored.
- Ruling: reuse the existing page-level FTS5 index and bounded SQLite excerpts for this milestone. No chunk table, vector database, or model SDK dependency is required.
- Ruling: use local excerpts when the key is absent. With a key, use one bounded Gemini structured-output request, and validate all returned citation IDs against the provided evidence.
- No servers or live Gemini calls are used for verification.
