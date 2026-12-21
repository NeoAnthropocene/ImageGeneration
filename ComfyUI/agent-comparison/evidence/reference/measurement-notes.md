# Reference-image measurement

Each method starts with its existing workflow and one fresh Sol editor thread. Setup covers enabling image-to-image generation and checking the native route. The setup meter is separate from the four revision meters. Each revision starts after the preceding PNG is available and before the editor reads the request or looks at the image. The closing checkpoint follows the validated editor handoff and precedes render submission. Renderer preparation, waiting and coordination between rounds are outside the editor windows.

The meter stores the same sanitized counters and checks as the prompt-only test. Cached input is a subset of input, and reasoning is a subset of output. Gross totals are input plus output. Uncached input subtracts cached input. The windows are times of observation and can include normal session context. They are measurements of these editor sessions, with one sequence per route.

The reference configuration takes the previous PNG through LoadImage and VAEEncode to the sampler at denoise 0.65. The prompt-only configuration starts from an empty latent with denoise 1.0. The comparison retains each method’s starting seed, weights and sampler. Each reference round changes the text and prior image input.

The render-only comparison replays the archived prompt-only text for each route and round. It feeds back its own output after the first round and does not contribute to any fresh editor total. Report native editor calls, validation, render waits, server execution and local staging separately. [Editor protocol](editor-instructions.md) · [Visual review method](visual-method.md) · [Prompt-only measurement notes](../revisions/measurement-notes.md)
