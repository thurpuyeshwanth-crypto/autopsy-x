# AUTOPSY X design

**Idea.** A radiology reading room. The log is a spine, seen on X-ray. Each bone is a stretch of the log, first line at the top, and the bone where the errors start is broken. The opening tells that story as you scroll. In the tool the same spine stands on the left, built from the user's own log, and a click on a bone opens its line.

**First screen.** The title is plain page text and nothing ever crosses it. The spine stands beside it with the break already showing, and a label says what it is. A visitor should never have to ask.

**Based on.** Reels the project's owner shared: scalebysarthak (giant type with one object across it), designwithalok's rose and summer day (one scene, scroll as a camera, hand-written WebGL, no animation library), and jonahwest.ai's seven details. Nothing was copied from the sites shown.

## Rules

- **Yellow (`--mark`) is the failure and nothing else:** the broken bone, the failing line, the ribbon between them and the finding. Never a button or a decoration. If nothing failed, nothing is yellow.
- **Two versions of code** use coral for what goes and green for what comes, never yellow. Evidence levels are words, not colours or percentages.
- **The printed report** is dark ink on white, with yellow only on the failing line.
- **The ribbon** joins the failing line to the diagnosis. The finding and its proof are always on screen together.
- Blue is lit film. Pale blue-white is bone, text and the main button. Amber is a warning, coral an error in text, green a success, and each comes with a word.
- **Type:** Archivo. Headings are the narrowest, heaviest cut, set big and tight. Reading text is the normal width at 16px or more. Monospace is only for code, logs and file names.
- Contrast is at least 4.5:1 for text and 3:1 for control borders.
- Square corners, thin lines, no cards, no shadows.
- **Words:** say what a button does. An error says what went wrong and what to do next. No small capital labels above headings and no numbered sections.

## Laptops come first

- The owner's laptop shows 1280 by about 640 pixels inside a browser window, so that is the size to design and test at. Then 1366 by 650 and 1536 by 730, then phones and large monitors.
- Height is scarce there. The diagnosis fits on one line where it can, and at least three of its reasons show without scrolling.
- The divider between code and findings can be dragged, moved with the arrow keys and reset with a double-click. Its place is remembered.

## The X-ray (`ui/spine.js`)

- It is computed as a real radiograph: the thickness of bone along each ray, then the film's exposure. The bone shape is made from formulas at start, so there is no model file. Its ends are domed and each pixel takes four samples, which keeps the edges smooth.
- It times itself once and draws coarser on slow graphics. It only redraws when something moves, except in the opening.
- Without WebGL 2 the spine is left out and everything else works the same.
- On phones the spine is in the opening only.

## Motion

- Scroll moves the camera. The spine glides from the opening into its column. A scan line runs down it when an investigation starts.
- Pages fade in with the mouse and change instantly with the keyboard. Buttons press in slightly.
- People who ask their system for less motion get still images and no movement.
