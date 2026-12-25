# DocWeft workspace design

DocWeft is a documentation workspace with a reading column. The sidebar, floating toolbar, and section rail use cool blue glass, fine borders, and restrained highlights. Light mode pairs ice-blue surroundings with white reading surfaces. Dark mode pairs navy chrome with opaque slate pages and responses. The desktop toolbar adds subtle SVG refraction where supported. Mobile uses simpler blur, and reduced transparency restores solid navigation surfaces.

Keep prose, source excerpts, tables, and code sharp and readable. Preserve standalone document URLs, keyboard navigation, scroll boundaries, and the separate saved-question navigation and response filter.

## Motion

The mobile library drawer is the main transition. Its edge opens in 250 ms and closes in 155 ms, with the icons, toggle, and reading surface stationary. Use a short ease-out on entry and a faster directional exit. A deliberate left swipe closes the drawer while vertical scrolling remains native. Theme and toggle feedback is brief. Navigation, filtering, and document jumps remain immediate. With reduced motion, the drawer changes width immediately and only the scrim fades briefly.
