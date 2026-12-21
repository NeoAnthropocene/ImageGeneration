# Independent visual review of the revision sequence

The review follows each route's own seed-63102 baseline and compares each revision to the immediately preceding image. The final round also compares the restored glass and transmitted color to that route's baseline. The images use new text conditioning at a fixed seed. Changes in viewpoint, framing, shape and shadows can still occur.

| Route | Baseline used |
|---|---|
| [Official MCP](../brief-warm/images/official-63102.png) | Tall pear body left of center, substantial dark collar and gold-colored leaf. A tabletop seam crosses the pink scene behind the bottle. The shadow runs almost horizontally to the right, with a bright green crescent and a cropped end. |
| [comfy-ts](../brief/images/ts-63102.png) | Smaller bottle with a slim dark-green neck and a tall brass-colored leaf on uninterrupted blush-pink stone. The shadow falls diagonally down and right, with a branching green caustic and a leaf-shaped tip at the edge. |
| [Recipe Kit](../brief/images/kit-63102.png) | Heavy, broad glass on pink stone, with a wide brass-colored leaf set in a dark cap. The long shadow runs up and right, exits the frame, and contains a bright triangular green caustic. |

## comfy-ts

| Round | Requested change and preservation |
|---|---|
| [1 · Cobalt](ts/round-1/image.png) | Deep cobalt glass and a saturated blue caustic replace green. Pink stone, a single brass-colored leaf, the pear outline and a rightward shadow remain. The bottle shifts a little right and becomes broader. A visible slab edge replaces the uninterrupted pink field, and the shadow angles less steeply down-right. |
| [2 · Slate](ts/round-2/image.png) | Textured charcoal slate with a jagged edge replaces the pink stone. The cobalt bottle and blue caustic persist. The bottle shifts up and left, the neck becomes taller, and the shadow angles more steeply down-right on the darker scene. |
| [3 · Lemon](ts/round-3/image.png) | One whole lemon sits left of the bottle with a visible gap. It reads fairly large beside the bottle. Blue glass, the slate edge and a blue caustic in the rightward shadow persist. The bottle moves to the center and its brass-colored leaf tilts farther right. |
| [4 · Emerald](ts/round-4/image.png) | Emerald glass and a green caustic return while the charcoal slate and one separated lemon carry through. The framing and down-right shadow are close to round three, with a slightly narrower body and a more upright leaf. The final bottle remains nearer the center than in the original pink-stone frame. |

## Official MCP

| Round | Requested change and preservation |
|---|---|
| [1 · Cobalt](official/round-1/image.png) | The bottle turns deep cobalt and a thin blue streak appears in the almost-horizontal rightward shadow. Pink stone and the left-side placement persist. The tabletop seam disappears, the glass becomes more rounded and flat-footed, and a gold collar replaces the original dark collar beneath the more tilted leaf. |
| [2 · Slate](official/round-2/image.png) | A matte charcoal slate slab replaces the pink stone. Cobalt glass, a blue caustic and a left-side bottle persist. The bottle grows taller in the frame and the leaf becomes broader and more horizontal. The dark shadow angles down-right across the slate and is clipped. |
| [3 · Lemon](official/round-3/image.png) | One whole lemon sits to the left with a broad gap. The cobalt bottle, matte charcoal slate and rightward shadow with a blue streak persist. The bottle moves near the center, its gold collar gives way to a dark blue rim, and more pale surroundings are visible beyond the slab. |
| [4 · Emerald](official/round-4/image.png) | Emerald glass and green transmitted light return. One whole lemon stays on the slate to the left, with a much narrower visible gap. The glass becomes more tapered and the bottle shifts left, nearer its original placement. The rightward shadow becomes nearly horizontal again and remains cropped. |

## Recipe Kit

| Round | Requested change and preservation |
|---|---|
| [1 · Cobalt](kit/round-1/image.png) | Deep cobalt glass and a distinct blue caustic replace green while pink stone and the brass-colored leaf remain. The bottle appears more squared and the view becomes much steeper. Its shadow stays on the right, but becomes a broad, short silhouette pointing more upward and fitting inside the frame. |
| [2 · Slate](kit/round-2/image.png) | Pink gives way to matte charcoal slate. Cobalt glass and a particularly vivid blue caustic remain. The bottle is rounder and has a gold collar. The shadow changes from an upward silhouette to a long diagonal pointing down-right and leaving the frame. |
| [3 · Lemon](kit/round-3/image.png) | One whole lemon appears at the lower left. It is relatively large and its outline almost meets the bottle, leaving little discernible separation. Blue glass, the brass-colored leaf, slate and the down-right shadow persist. The bottle moves upward in frame and the entire shadow tip is visible. |
| [4 · Emerald](kit/round-4/image.png) | The bottle and cast light return to emerald green, and the slate and single whole lemon remain. A narrow gap is now visible. The bottle becomes smaller and narrower, and its rightward shadow lengthens. The original bottle was larger and its shadow pointed farther upward. |

All three final frames show emerald glass, green transmitted light, matte charcoal slate and a single whole lemon on the left. A rightward shadow and one brass-colored leaf remain recognizable throughout. Each route also changed framing, bottle details or shadow geometry with a fixed seed. The Kit round-three lemon had little discernible separation, while SDK and Official round three showed a clear gap. The SDK round-four framing was the closest to its immediate predecessor in this review. These observations apply to the individual trajectories and their distinct prompts, baselines and samplers.
