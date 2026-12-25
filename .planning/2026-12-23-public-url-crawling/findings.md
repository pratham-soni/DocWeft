# Implementation decisions

- Public URL mode supports HTTPS on standard port 443 and static HTML. The supplied page's host and documentation section define the scope, and existing sample data is migrated in place.
- Each connection uses a checked public IP while preserving certificate verification for the original hostname. Redirects are validated before any new request. There is no proxy, authentication, or browser execution in public URL mode.
- Protego parses robots.txt. Follow the website's crawl rules and respect slower crawl delays. Stop when throttled.
- The UI explains the limit of 25 pages and preserves the offline sample as an explicit shortcut.
