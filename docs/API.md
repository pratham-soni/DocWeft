# DocWeft API reference

This reference covers the routes implemented today. The [project plan](PROJECT_PLAN.md) also lists proposed features.

Use the backend directly at `http://127.0.0.1:8000` or use the Next.js proxy at `http://127.0.0.1:3000/api/…`. The frontend sends relative `/api/…` requests. If you run the API on a different port, set `DOCWEFT_API_ORIGIN` before starting Next.js.

## Application endpoints

| Method | Path | Success | Used by | Result |
|---|---|---|---|---|
| GET | `/api/health` | 200 | Local checks | Returns `{"status":"ok"}`. |
| GET | `/api/sources` | 200 | API clients | Lists the bundled sample source with its ID, name, and root URL. The current UI uses a fixed sample shortcut. |
| GET | `/api/knowledge-bases` | 200 | Library | Lists knowledge bases, newest first, with page counts. |
| POST | `/api/knowledge-bases` | 201 | Create form | Creates an empty knowledge base from a public HTTPS URL or the bundled sample. |
| PATCH | `/api/knowledge-bases/{knowledge_base_id}` | 200 | Workspace rename | Saves a trimmed `name` of 1–80 characters and returns `id` and `name`. |
| DELETE | `/api/knowledge-bases/{knowledge_base_id}` | 204 | Remove confirmation | Permanently removes the knowledge base, extracted pages, search entries, crawl history, and saved responses. Returns 409 if that base has an active crawl. |
| POST | `/api/knowledge-bases/{knowledge_base_id}/crawls` | 202 | Start crawl / Run crawl again | Queues a crawl and returns its run record. The request has no JSON body. |
| GET | `/api/knowledge-bases/{knowledge_base_id}/crawls/latest` | 200 | Knowledge base view | Returns the latest crawl for the knowledge base, or JSON `null` if no crawl has started. |
| GET | `/api/crawls/{crawl_id}` | 200 | Crawl polling | Returns the latest status and page count for one crawl. The frontend checks active crawls every 2–8 seconds, with longer waits when progress is unchanged. |
| GET | `/api/knowledge-bases/{knowledge_base_id}/pages` | 200 | Extracted pages list | Lists page summaries for one knowledge base. |
| GET | `/api/knowledge-bases/{knowledge_base_id}/pages/{page_id}` | 200 | Page viewer | Returns one page with its Markdown. The page must belong to the requested knowledge base. |
| POST | `/api/knowledge-bases/{knowledge_base_id}/ask` | 200 | Ask your docs | Saves and returns a cited answer, matching excerpts, or insufficient evidence. |
| GET | `/api/knowledge-bases/{knowledge_base_id}/answers` | 200 | Responses section | Lists up to 50 saved responses for this knowledge base, newest first. Optional `q` matches all space-separated keywords in saved questions, ignoring case. Search includes older saved questions. |

The IDs in route parameters are integers.

## Frontend routes

| URL path | View |
|---|---|
| `/` | Knowledge base library |
| `/knowledge-bases/{knowledge_base_id}` | Knowledge base and its crawl activity and extracted pages |
| `/knowledge-bases/{knowledge_base_id}/pages/{page_id}` | An extracted page within its knowledge base |

## Request and response fields

- **Create knowledge base** — send JSON with a `name` of 1–80 characters after trimming. Choose either a `source_url` such as `https://www.iana.org/help/example-domains` or `"source_id": "sample-docs"` for the offline sample. Public URLs must use HTTPS, the standard port, and no query parameters.
- **Knowledge base** — `id`, `name`, `source_id`, `source_url`, `created_at`, and `page_count`. For public sites the returned `source_id` is `public-url`. For sample bases the `source_url` is null.
- **Crawl** — `id`, `knowledge_base_id`, `status`, `pages_saved`, `error`, `started_at`, and `finished_at`. Poll the returned ID while the state is `queued` or `running`. Terminal states are `completed`, `failed`, and `interrupted`. A completed crawl can carry an `error` message describing skipped pages.
- **Page summary** — `id`, `title`, `url`, and `updated_at`. Page detail adds `markdown`.

Typical errors are **404** for missing resources, **409** when starting a crawl while another is active or removing a knowledge base with a queued or running crawl, and **422** for invalid input. Cross-site write requests can return **403**. API errors use a `detail` field, which may contain a message or a validation error list. If the site fails during an accepted background crawl, the polling endpoint reports the failure in the crawl record.

## Ask your docs

Send JSON with a `question` of 1–1000 characters after trimming. You can supply a `page_id` from this knowledge base when asking for a page title. The title of the selected page (or the only saved page) comes straight from the extracted metadata. Other questions search the entire knowledge base.

Each saved response has an `id`, `question`, `created_at`, a `status` (`answered`, `excerpts`, or `insufficient_evidence`), an `answer` (text or null), and `sources`. Each source contains the saved page `id`, `title`, original `url`, and supporting `excerpt`. When Gemini is configured, successful answers include only citations selected from the supplied passages. Without a key, the endpoint returns matching excerpts. With no supporting evidence it returns an empty source list.

Reading or searching saved responses does not call Gemini. Failed requests are shown as errors and do not appear in response history.

The API returns **502** for an invalid model response or a transport failure. It returns **503** when Gemini reports a quota limit or temporary unavailability, or the model ID is invalid. Error bodies contain a DocWeft message in `detail`.

```sh
curl http://127.0.0.1:8000/api/knowledge-bases/1/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"How do I configure retries?"}'
```

Replace `1` with a knowledge base ID containing the relevant extracted pages.

## Try the workflow

With FastAPI running on port 8000:

```sh
curl -i http://127.0.0.1:8000/api/knowledge-bases \
  -H 'Content-Type: application/json' \
  -d '{"name":"Atlas example","source_id":"sample-docs"}'

# Replace 1 with the knowledge base ID returned above.
curl -i -X POST http://127.0.0.1:8000/api/knowledge-bases/1/crawls

# Replace 1 with the crawl ID returned by the POST above.
curl http://127.0.0.1:8000/api/crawls/1

# Use the knowledge base ID again when listing its pages.
curl http://127.0.0.1:8000/api/knowledge-bases/1/pages
```

## FastAPI developer routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/docs` | [Interactive Swagger UI](http://127.0.0.1:8000/docs). |
| GET | `/redoc` | [ReDoc reference](http://127.0.0.1:8000/redoc). |
| GET | `/openapi.json` | [Machine-readable API definition](http://127.0.0.1:8000/openapi.json). |
| GET | `/docs/oauth2-redirect` | FastAPI-generated Swagger UI helper route. |

These developer routes are served directly by FastAPI. The Next.js rewrite only forwards `/api/…`.
