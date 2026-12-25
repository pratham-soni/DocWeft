# Implementation decisions

- The repository directory moved and was outside the session's writable roots. Work was prepared in an isolated temporary folder, then transferred with filesystem approval.
- The first feature supports the four supplied Atlas SDK sample pages. The crawler uses a bounded fixture reader, suppresses external and out-of-scope links, and creates no outbound network requests.
- One FastAPI process schedules each crawl. SQLite persists knowledge bases, pages, FTS5 index entries, and crawl status. Next.js proxies API requests to the local backend.
- The project documents define the architecture. The user's request authorizes the first UI feature and local setup.
- Search UI, AI answers, externally configured sources, and account management are outside this milestone.
