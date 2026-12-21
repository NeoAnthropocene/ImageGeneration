# Reference-image revision review

The starting images are the same [Official MCP baseline](../brief-warm/images/official-63102.png), [comfy-ts baseline](../brief/images/ts-63102.png), and [Recipe Kit baseline](../brief/images/kit-63102.png) used in the [prompt-only revision test](../revisions/visual-review.md). In each reference chain, the first edit starts from that route’s baseline and each later edit starts from the preceding image in the same chain.

The fresh editor chains use their own prompt wording. The replay chains use the exact archived prompt-only text for each route and round. The replay compares the full image-to-image configuration with prompt-only generation, including the change to denoise 0.65. [Review criteria](visual-method.md)

## Fresh comfy-ts editor

| Round | Requested changes | Continuity and comparison with prompt-only |
|---|---|---|
| [1 · Cobalt](ts/round-1/image.png) | The neck and thick rim read dark blue, but the center of the glass is pale gray-blue rather than deep cobalt. The transmitted highlight is cool cyan-blue. Pink stone and the rightward shadow remain. | The bottle outline, slim brass-colored leaf, position and shadow silhouette stay close to the original. The prompt-only revision gives a much stronger cobalt color, and changes the framing and slab geometry. |
| [2 · Slate](ts/round-2/image.png) | A new slab edge separates a warm gray-pink stone from the blush background. The texture reads matte, but the surface stays much lighter and warmer than charcoal. Blue glass details and blue light in the shadow remain. | The leaf, bottle position and long down-right shadow stay close to round one. The prompt-only version gives clearly charcoal slate and deeper cobalt, with a different neck profile and darker lighting. |
| [3 · Lemon](ts/round-3/image.png) | One small whole lemon appears on the left with a distinct gap. The glass and cast light read more strongly blue. The slab is more neutral gray but still looks lighter than charcoal. | The bottle, leaf and rightward shadow stay close to round two. Prompt-only had a comparatively large lemon and moved the bottle toward the center. |
| [4 · Emerald](ts/round-4/image.png) | The vivid blue shifts to muted gray-green glass and teal-green cast light. The original emerald saturation does not fully return. One small separated lemon stays on the slate-like gray surface. | The bottle, leaf and shadow keep nearly the same geometry as round three and the original. The prompt-only final has richer emerald and darker slate, with a larger lemon and the bottle nearer the center. |

## Fresh Official MCP editor

| Round | Requested changes | Continuity and comparison with prompt-only |
|---|---|---|
| [1 · Cobalt](official/round-1/image.png) | The rim gains a blue cast, but the glass interior looks pale cyan and the cast light includes a green crescent. It does not read as deep cobalt. Pink stone and the rightward shadow remain. | The original silhouette, black collar, turned brass leaf, tabletop seam and nearly horizontal shadow stay recognizable. Prompt-only gives deep cobalt and a blue streak, with a squatter body, gold collar and no tabletop seam. |
| [2 · Slate](official/round-2/image.png) | The surface shifts toward pale beige and gains an irregular slab outline. It does not become charcoal. Blue glass edges and a brighter blue highlight in the rightward shadow remain visible, with a comparatively faint blue center. | Bottle scale and leaf stay close to round one, and the original seam and horizontal shadow persist. The prompt-only revision changes the stone to charcoal, and moves to a steeper shadow with a different collar and leaf. |
| [3 · Lemon](official/round-3/image.png) | One small whole lemon appears at the front left but overlaps the bottle in the image. A medium-gray slab appears under both objects, with pale beige still visible around it. Glass and the rightward cast light read blue. | The original bottle, leaf, seam and low rightward shadow remain close. Prompt-only placed a single lemon with a clearer gap, used darker slate and moved the bottle toward the center. |
| [4 · Emerald](official/round-4/image.png) | The bottle turns muted teal-green with dark blue still around the rim. A subtle green highlight returns to the rightward shadow. The slate-like slab darkens and the one small lemon still touches or overlaps the bottle. | The body, dark collar and tabletop seam remain close to the original. The leaf becomes a little more upright. Prompt-only gives clearer emerald color and a visible gap around the lemon. |

## Fresh Recipe Kit editor

| Round | Requested changes | Continuity and comparison with prompt-only |
|---|---|---|
| [1 · Cobalt](kit/round-1/image.png) | The body becomes clear aqua-blue with a navy rim and a bright cyan caustic. It falls short of deep cobalt. The stone stays pink and the shadow remains rightward. | The thick base, broad brass-colored leaf, dark collar and triangular cast-light pattern stay close to the baseline. Prompt-only gives a saturated cobalt body and changes the view and shadow silhouette substantially. |
| [2 · Slate](kit/round-2/image.png) | The stone loses a little pink but remains pale warm gray, far lighter than charcoal. The bottle remains pale blue with dark blue edges, and the triangular blue transmitted light is clear. | The bottle and leaf barely shift, and the long up-right shadow stays close to round one. The prompt-only revision uses darker slate and swings the shadow down-right. |
| [3 · Lemon](kit/round-3/image.png) | One lemon appears at the left but sits partly behind the bottle. Its outline is occluded and there is no gap. The bottle is bluer and the slate-like surface stays light gray. | The bottle position and broad leaf barely move. The triangular blue caustic and rightward shadow persist. The prompt-only lemon is fully visible on dark slate, with little discernible separation from the bottle. |
| [4 · Emerald](kit/round-4/image.png) | The bottle returns to recognizable green-teal and the triangular caustic turns green. The medium-gray surface persists and the single lemon remains partly hidden behind the bottle. | The heavy body, cap, leaf and rightward shadow stay extremely close to round three and the baseline. Prompt-only gives a clearer gap, darker slate and a different framing and shadow angle. |

Across the fresh sequences the body, leaf, framing and direction of the shadow generally stayed closer to the original than in the prompt-only images. All three started with a weaker cobalt recolor than prompt-only and produced lighter stone in round two. All three added one lemon. SDK showed a clear gap, Official placed the lemon against the front edge of the bottle, and Kit partly occluded the lemon behind it. The final frames shifted back toward green without erasing the other requested changes, but the glass was often muted and the two close lemon placements persisted.

## Matched-prompt reference replay

| Route and round | What changes when the same text also uses the preceding image |
|---|---|
| [comfy-ts 1](control/ts/round-1/image.png) | Navy edges and pale glass replace the saturated cobalt in the prompt-only result. The original bottle and branching shadow are far more recognizable. This replay’s decoded RGB exactly matches the fresh SDK round one. |
| [comfy-ts 2](control/ts/round-2/image.png) | The gray-pink slab is lighter than the prompt-only charcoal slate. The leaf, slender body and long shadow stay close to the prior frame. |
| [comfy-ts 3](control/ts/round-3/image.png) | One whole lemon appears clearly separated and smaller than with prompt-only. Bottle position stays steady and the slab stays lighter than charcoal. |
| [comfy-ts 4](control/ts/round-4/image.png) | The glass and cast light turn muted teal-green, with the separated lemon kept. Prompt-only gives richer emerald, darker slate and a different bottle placement. |
| [Official MCP 1](control/official/round-1/image.png) | The original silhouette, collar, seam and low rightward shadow remain. The body looks pale cyan and the caustic still has a green crescent. Prompt-only gives a deeper cobalt and changes the silhouette. |
| [Official MCP 2](control/official/round-2/image.png) | The background and surface remain beige, with cool blue glass edges and a bright blue shadow highlight. The prompt-only charcoal slab is much darker. |
| [Official MCP 3](control/official/round-3/image.png) | The one lemon is large and partly occluded behind the bottle, with no clear gap. The bottle stays left and the gray slab appears under it. The prompt-only lemon is separated and its bottle moves right. |
| [Official MCP 4](control/official/round-4/image.png) | Green returns in the bottle and transmitted light, and the foreground slab darkens. The original black collar and shadow geometry persist. The lemon remains partly hidden. Prompt-only achieves a small visible gap. |
| [Recipe Kit 1](control/kit/round-1/image.png) | The bottle keeps the original heavy outline and up-right shadow, with pale blue glass and cyan transmitted light. Prompt-only gives much deeper cobalt and a broader, steeper shadow. |
| [Recipe Kit 2](control/kit/round-2/image.png) | The surface remains light warm gray and pink rather than charcoal. Almost the same bottle and triangular blue caustic continue from round one. The prompt-only surface is distinctly dark. |
| [Recipe Kit 3](control/kit/round-3/image.png) | One lemon is partly hidden behind the bottle on the left. The blue glass, caustic and rightward shadow stay recognizable. Prompt-only shows the whole lemon on darker slate, with little discernible gap. |
| [Recipe Kit 4](control/kit/round-4/image.png) | Green glass and green cast light return while the lemon stays partly occluded. The image retains the original shadow and thick rounded bottle more closely than the prompt-only final. The slate remains lighter and the lemon less separated. |

The matched-prompt results repeat the main trade-off. The reference keeps more of the original bottle placement, leaf and shadow geometry. At the tested denoise setting, it also weakens the initial cobalt and slate changes. Only the SDK matched-prompt sequence has a clear lemon gap; the other two place the lemon partly behind the bottle. Fixed text therefore still shows the continuity and adherence difference between the two tested generation configurations.

| Route | Fresh reference | Matched-prompt reference | Prompt only |
|---|---:|---:|---:|
| Official MCP | 12.61 | 13.52 | 49.71 |
| comfy-ts | 13.38 | 13.31 | 47.74 |
| Recipe Kit | 9.88 | 9.61 | 48.04 |

These are mean absolute RGB differences to the previous frame, averaged over four revisions per chain. The first comparison uses the original baseline. The scale is 0–255 per channel. Larger intended color and surface changes also raise the measure, so it describes pixel change and cannot establish visual adherence or identity by itself. [Reference audit](render-audit.json) · [Prompt-only audit](../revisions/render-audit.json)
