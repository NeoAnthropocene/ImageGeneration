# Still handoff

The editable frontend deliverable is `still.workflow.json`. The executable API prompt is `still.prompt.json`, extracted from the successful native strip receipt. The source `workflow.json` was kept intact.

| Export | Native source | API source | Dimensions |
| --- | --- | --- | --- |
| `intel/hero`, SaveImage 101 | Hero instance 100, inner VAEDecode 8, link 311 via reroute 1 | VAEDecode 207 | 512 × 512 |
| `intel/catalog`, SaveImage 201 | Catalog VAEDecode 148, link 312 via reroute 2 | VAEDecode 148 | 512 × 512 |
| `intel/catalog-thumb`, SaveImage 203 | Catalog VAEDecode 148, link 313 via reroutes 2 and 3, area ImageScale 202, then link 314 | ImageScale 202 from VAEDecode 148 | 256 × 256 |

Inside the Hero definition, node 28 now selects the installed `z_image_turbo_int8_convrot.safetensors` in place of the unavailable `z_image_turbo_int8_convrot_legacy.safetensors`. Node 27 now asks for cool diffuse morning window light from the left on honed pale gray marble, with a clearly visible short, soft green shadow to the right. It keeps the square left-of-center editorial composition, whole pear-shaped transparent emerald perfume bottle, sculpted brass leaf stopper, and absence of lettering and props. Link 312 moved from Hero node 100 to the Catalog decode and joins the existing Catalog reroute at 2. Source socket and reroute membership lists reflect the move. Node IDs, groups, subgraph and reroute IDs, Catalog prompt and size, sampler settings and seeds 63102 are preserved.

## Checks and receipts

- **Native list**. One compact `list_tools` call identified the four capabilities.
- **Native describe**. Two `describe_tool` calls read `get_workflow` and `create_workflow`.
- **Native call**. Seven successful tool invocations with warnings where indicated. `still-inspect` contains `get_workflow` analyze and strip and `create_workflow` verbose UNETLoader node info. `still-convert` contains a strip on the first normalized copy and a query on the edited frontend graph. `still-normalize` contains the final strip with 22 nodes and no conversion warnings. `still-validate` contains static validation of that exact API prompt, which passed with three graph-health warnings about loaders duplicated across the preserved Hero and Catalog branches. No jobs were queued.
- **Conversion limitation**. Native inspection of the original misread the top-level object links and resolved the Hero exposed widget links incorrectly. The first local normalization also converted inner links to tuples, which Artokun expects to be objects. The final conversion-only copy uses tuples at the root and objects inside the subgraph, with unused external Hero inputs omitted to use the serialized inner defaults. Artokun resolved all links and produced the API prompt from that copy.
- **Local scripting**. Python inspected the supplied JSON, applied the two Hero widget edits and link 312 move to the frontend copy, built the conversion-only copies, saved the native receipts, extracted the final API JSON, and asserted the three branch sources, dimensions and sampler seeds. The native editing interface operates on API graphs, so local scripting made the edits directly in the frontend deliverable.
- **Direct metadata**. Zero manual loopback GETs. Node info, inspection, conversion and validation made their own read-only requests via the approved bridge, itemized in the receipts.
- **Invocation errors**. The first meter sample had no cumulative worker event and a retry succeeded. PowerShell redirection and command substitution each failed to launch Python with a sandbox named-pipe denial. A plain invocation and then the Python capture wrapper succeeded. One capture completed and saved its receipt before the display failed on a Unicode character. UTF-8 output fixed the display. The plain discovery was replayed once to preserve its receipt. Each named native step has the exact `.ops.json` and `.receipt.json` under this arm.
