# Brick Breaker icon artwork

Vibes uses separate original code-native artwork in `vibes-icon.json`: a 16x16
cyan/violet pixel V on navy, with an explicit RGBA palette. `build_vibes.py`
converts it using nearest-neighbor sampling to the 32-pixel texture and the
76-pixel visible region at (5,5) inside the tiled 128-pixel texture. No generated
Brick Breaker artwork is edited or reused for the Vibes system icon.

Generated with the built-in image generation tool on 2026-11-26. The new artwork
is saved in `brick-breaker-source.png`. `icon-32.png` and `icon-86.png` show the
exact six-color RGB555 pixels encoded for the watch. The source is resized with
nearest-neighbor sampling and no dithering by `brand_game.py`.

Prompt:

> Create a square app icon for a tiny 86x86 pixel children's smartwatch screen,
> for a Brick Breaker game. Brand-new artwork. Flat bold pixel-art arcade style,
> extremely simple with hard crisp edges, no gradients, no textures, no text or
> letters. Centered square midnight navy background with a thick cyan inset square
> border. Three rows of rectangular bricks near the top, four bricks per row:
> coral red top row, golden yellow middle row, lime green bottom row. One white
> ball around the middle with two short cyan diagonal trail squares, and a broad
> cyan paddle near the bottom. Use only 8 flat colors and large geometric shapes,
> legible also at 32x32. Full square image, opaque background. No shadows, no
> complex shading, no perspective, no extra objects.

The generated image required a fixed palette during format conversion to preserve
the red, yellow, green, cyan, navy, and white features at small dimensions.
