# What the ComfyUI server measured

All 16 jobs succeeded. ComfyUI reported zero cached nodes in each job. Across the 16 jobs, the median time from execution start to success was **7 ms**, with a range of **5–13 ms**.

For each record in [server history](server-history.json), subtract the execution_start timestamp from execution_success in milliseconds. Use the filename prefix for the method and its numeric suffix for run order. The [per-run table](server-timing.csv) adds the RGB color read from each saved PNG. A second Pillow check verified that every output was 128 × 128, all 16,384 pixels had one color and each method produced all four requested colors. The order varied by method.

These server events exclude queue wait before execution and the client's completion handling. Client timings include different amounts of setup, polling, data transfer and parsing. The gap cannot be attributed entirely to any single step. This model-free test measures how quickly an agent can receive a trivial result. It cannot predict GPU throughput, creative quality or agent reasoning time.
