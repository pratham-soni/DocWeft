# Implementation decisions

- Real Next.js links use knowledge base and page IDs in the URL. Browser navigation chooses the view. A direct link to an unknown or removed record displays a missing-record message.
- Removing a base deletes its pages, search rows, and crawl records in a single SQLite transaction. Concurrent crawl starts and removals serialize before either checks the base. Existing databases acquire a persistent ID sequence so future links cannot reuse a removed knowledge base ID.
- The app uses a native confirmation dialog. Active crawls block removal.
- User requested serverless verification for this task. No development or production server was started.
