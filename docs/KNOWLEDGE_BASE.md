# DocWeft knowledge base implementation brief

Start with **SQLite FTS5 retrieval and one Gemini generation call**. A knowledge base consists of one approved documentation source, its latest indexed pages, and passages with source metadata. This is retrieval-augmented generation (RAG) using keyword retrieval.

## Create, crawl, search, and cite

1. **Create.** The Next.js “New knowledge base” form accepts a display name and a configured source. Submit `POST /api/knowledge-bases` with `name` and `source_id`. FastAPI validates the source against the configured catalog and returns 201 with the new ID. Keep crawl boundaries in server-side config. The new knowledge base starts empty.
2. **Crawl.** Start a crawl with `POST /api/knowledge-bases/{id}/crawls`. The UI polls the run and displays stored page results. Fetch at most 25 HTML pages from the chosen docs scope. Preserve canonical URL, title, actual heading anchor where present, and page content. Treat fetched pages as data.
3. **Index.** Split cleaned content at headings and paragraph boundaries. Start with passages of about 300–500 tokens, keeping short code blocks intact. Store the knowledge base ID, page ID, heading, text and revision. Commit changed page and FTS entries together. Skip reindexing unchanged pages. Handle empty crawls and pages that fail explicitly in the UI.
4. **Retrieve.** Use literal search terms with a bound FTS5 query parameter. Filter to the selected knowledge base before applying the limit and sort BM25 scores ascending. Show the matches in the UI before integrating AI. Use the same retriever for `POST /api/knowledge-bases/{id}/ask`. Send up to five passages and a starting evidence budget of 3,000 input tokens. If none match, show insufficient evidence without calling Gemini.
5. **Answer.** Send the question and labeled passages to Gemini. Ask for short claims with one or more evidence IDs per claim, or an explicit insufficient-evidence outcome. Pydantic validates the response shape. The backend rejects unknown or missing IDs and builds source URLs, labels, and excerpts from the exact passage snapshot sent with that request. Only use an anchor when the source supplies it. A valid ID does not prove the passage supports the claim.

## Decisions and upgrade triggers

| Question | MVP decision |
|---|---|
| Vector database | Skip it. SQLite FTS5 covers exact terms and technical names. If paraphrase tests expose repeated misses, compare lexical retrieval with a small local vector scan over stored embeddings before adding a dedicated service. |
| RAG or long-context stuffing | Use retrieval to limit evidence per question. On a tiny fixed corpus, use full cleaned text as an evaluation baseline and compare citation support, latency, and input tokens. |
| Citation exercises | Use known passages in a fixture, check ID integrity and citation rendering automatically, then manually assess whether the cited text actually supports each claim. |
| Temperature | Omit sampling parameters for the proposed Gemini 3.5 Flash-Lite integration. Google deprecates them for this model. Pin the model and prompt for comparisons. For another model, consult its guidance before testing overrides. |

## Resources needed before each milestone

- **Local setup:** Python with SQLite FTS5, Node.js compatible with the chosen Next.js version, dependency lockfiles, and a local writable SQLite data directory. SQLite FTS5 passed a smoke check in the preceding plan revision.
- **First feature:** an owned static docs fixture with three to five pages, a configured source ID and crawl limits, a FastAPI test client, and the existing DocWeft prototype as the UI reference. Use a test transport for the fixture.
- **AI integration:** Google Gen AI SDK, a backend-only Gemini key for live tests, and a fake provider for routine tests. Start by checking access, structured output, and account quota for `gemini-3.5-flash-lite`. Google's price list shows a free tier for the model. Live access is still unverified and does not block the first feature.
- **Evaluation:** a fixture with versioned facts, a labeled set of 20 questions including exact terms, paraphrases, multi-passage answers, and out-of-scope requests. Record recall@5 for answerable cases, citation support per claim, abstention on absent answers, input tokens, and latency.

**Build first:** create one knowledge base from the fixture source, start its crawl, and open extracted pages from the UI. Verify that a second knowledge base cannot see the first one's search results. Add source-linked search next, then Gemini.

Example exercise: a fixture says the retry limit is 3. Confirm the answer cites the retry section. Change it to 5 and recrawl. Verify the old text disappears from search while the new answer cites the updated excerpt. An unrelated passage with a valid ID fails the human support check. An ID outside the supplied evidence fails the automated check. An unsupported plan question should receive an insufficient-evidence outcome.

## Primary references

- [SQLite FTS5 and BM25](https://www.sqlite.org/fts5.html)
- [Gemini structured outputs and validation](https://aistudio.google.com/docs/structured-output#best-practices)
- [Gemini long context](https://aistudio.google.com/docs/long-context)
- [Gemini embeddings](https://aistudio.google.com/docs/embeddings)
- [Gemini sampling parameter deprecation](https://aistudio.google.com/docs/whats-new-gemini-3.6#sampling-parameter-deprecation)
- [Gemini 3.5 Flash-Lite pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
