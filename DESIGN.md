# AUTOPSY X design

**Idea.** An X-ray viewer. The evidence (logs and code) sits on dark film on the left. The findings sit on a clear page on the right. Both are visible together, and every finding links to the line that proves it.

**Based on.** Two reels: scalebysarthak's on Emil Kowalski's skills, Impeccable and Taste Skill, and jonahwest.ai's seven details of an expensive website. The published guidance of those three skills was read. Nothing was copied from them, and they are not installed.

## Rules

- **Yellow (`--mark`) means "this is the failing line".** Never use it for buttons, headings or decoration.
- Red, amber and green only mean error, warning and success, and always come with a word or a sign.
- Blue (`--act`) is for links and the main button of a page. One main button per page.
- Colours are named in `ui/style.css` with a light and a dark value. Use the names. The page follows the system theme and the film is always dark.
- **Type:** Archivo, slightly condensed for headings. Monospace is only for code, logs and file names. Body text is 16px and nothing is under 12.5px.
- Contrast is at least 4.5:1 for text and 3:1 for control borders.
- Separate things with space and thin lines, not with a card around everything.
- **Words:** say what a button does. An error says what went wrong and what to do next. No capital-letter labels above headings, no numbered sections, no slogans.

## Motion

- The marker is drawn across the failing line once, when the finding arrives. That is the one showpiece.
- Changing page with the mouse fades in over 200ms. With the keyboard it is instant.
- Buttons press in slightly. Nothing takes longer than 420ms, except the short glow on a line you jump to and the dot shown while a model is reading.
- People who ask their system for less motion get none of the movement.

## Left out on purpose

Parallax, scroll effects and media entrances from the second reel. They suit a website that sells something. Here they would slow down someone trying to fix a problem.
