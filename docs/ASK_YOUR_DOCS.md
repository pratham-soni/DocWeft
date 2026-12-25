# Ask your docs requirements

From a knowledge base or its extracted page, open **Ask your docs** to submit a question and review responses with clickable evidence. The demo's answer and evidence layout is the visual reference. The panel reads only the knowledge base in the current URL and provides feedback for empty evidence and request failures. The latest 50 responses are available per knowledge base across visits. Removing a knowledge base also removes its saved questions and answers. History reads use SQLite and do not call Gemini.

The backend ranks saved pages with SQLite FTS5, using query terms and filtering to the selected knowledge base before the result limit. It supplies up to five relevant excerpts with a total excerpt budget of 6,000 characters. Start with public crawl content already stored in DocWeft. Excerpts carry a page ID, title, source URL, and the exact text sent for an answer. Citations open the saved page. A question asking for the title of a selected or sole saved page can use the stored title directly.

With `GEMINI_API_KEY` configured on the backend, Gemini can compose an answer supported by those excerpts. Use `DOCWEFT_GEMINI_MODEL` to override `gemini-3.5-flash-lite`. Bound the generation request, omit sampling overrides and external tools, and validate cited IDs. Without a key, the same panel can display matching excerpts labeled as such. If retrieval finds no match or Gemini indicates insufficient evidence, show that explicitly. Provider errors use a controlled error response.

FastAPI creates the response-history table in the existing SQLite file on startup. Automated tests use a temporary database and mock Gemini. A live smoke check uses one request with the configured backend key.

[Gemini generateContent reference](https://aistudio.google.com/api-reference/generate-content) · [Structured output](https://aistudio.google.com/docs/structured-output) · [SQLite FTS5](https://www.sqlite.org/fts5.html)
