# Progress

- Browser reproduction on page 38 confirmed missing heading navigation, oversized default reader, and an extra numbered citation link.
- Outline uses rendered headings so code blocks do not produce entries. IDs include the page ID and heading order to distinguish duplicates.
- Reader scrolls within a compact pane and can be expanded. Original evidence disclosures remain.
- Next.js production build and three frontend polling tests passed.
- Independent review found that React could remount retained level-one headings. Stabilized the Markdown components so the targets survive expansion, and retained the original heading level in the outline.
- Final browser checks passed at 390 px and 1280 px. The comparison heading jumped into view, expansion worked, numbered links were absent, and source disclosures remained. The desktop fixture verified that an extra level-one heading retains its target after expansion.
- Verified against the already-running app. No servers were started or restarted.
