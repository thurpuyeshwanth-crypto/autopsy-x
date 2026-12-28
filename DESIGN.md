# AUTOPSY X design

**Idea.** A radiology reading room. The log is a spine, seen on X-ray. Each bone is a stretch of the log, first line at the top, and the bone where the errors start is broken. The opening tells that story as you scroll. In the tool the same spine stands on the left, built from the user's own log, and a click on a bone opens its line.

**Based on.** Reels the project's owner shared: scalebysarthak (giant type with one object across it), designwithalok's rose and summer day (one scene, scroll as a camera, hand-written WebGL, no animation library), and jonahwest.ai's seven details. Nothing was copied from the sites shown.

## Rules

- **Yellow (`--mark`) is the failure and nothing else:** the broken bone, the failing line, the ribbon between them and the finding. Never a button or a decoration. If nothing failed, nothing is yellow.
- **The ribbon** joins the failing line to the diagnosis. The finding and its proof are always on screen together.
- Blue is lit film. Pale blue-white is bone, text and the main button. Amber is a warning, coral an error in text, green a success, and each comes with a word.
- **Type:** Archivo. Headings are the narrowest, heaviest cut, set big and tight. Reading text is the normal width at 16px or more. Monospace is only for code, logs and file names.
- Contrast is at least 4.5:1 for text and 3:1 for control borders.
- Square corners, thin lines, no cards, no shadows.
- **Words:** say what a button does. An error says what went wrong and what to do next. No small capital labels above headings and no numbered sections.

## The X-ray (`ui/spine.js`)

- It is computed as a real radiograph: the thickness of bone along each ray, then the film's exposure. The bone shape is made from formulas at start, so there is no model file.
- It times itself once and draws coarser on slow graphics. It only redraws when something moves, except in the opening.
- Without WebGL 2 the page shows the title as plain text and works the same.
- On phones the spine is in the opening only.

## Motion

- Scroll moves the camera. The spine glides from the opening into its column. A scan line runs down it when an investigation starts.
- Pages fade in with the mouse and change instantly with the keyboard. Buttons press in slightly.
- People who ask their system for less motion get still images and no movement.
