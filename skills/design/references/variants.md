# Parallel design variants

For a round where several designers each make one option at once.

1. Before spawning, the main session writes one shared file in the round's folder: the mock data, the formatters (dates, money, names) and the routing contract (the views and their `#fragment` names). Without it each variant invents its own data and the comparison is about content, not design.
2. Every designer gets the same Input (the shared file, the content, the viewport widths) and one distinct direction named by its idea (`harness:design`, A mock-up round). Each writes in its own folder and edits no shared file.
3. The brief's Judge is `main session screenshots`: designers check structure and CSS braces only. After the wave, the main session runs `harness-shot` on each variant at 1280 and 390 (one `--fragment` per view), reads the PNGs and compares them.
4. A change to the shared file after the wave starts goes to every designer in one message, never to one.
