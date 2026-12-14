# Suno v6 Techno Description Generator

Standalone, offline tool: **`/suno-description-generator.html`** (repo root).
Double-click it — no server, no build step, no external dependencies.

## Using it

1. Turn on Suno's **Instrumental** toggle.
2. Pick a category tab (Bass, Kick, Drums, Hats, Synth, Lead, Brass, Core,
   Atmosphere, FX, Artefacts, Distortion & Texture, + Genre/Mood/Tempo/Key).
3. **Roll** for a random ~300-character description (one entry per subgroup,
   260–320 chars), click chips by hand, or mix both. 📌 pins survive rolls.
4. **Copy** and paste into Suno's Style field. Unwanted elements go in
   Exclude Styles — the reminder bar copies `vocals, singing, spoken word`.

Selections and pins are remembered per category in `localStorage`.
Press `R` to roll.

## Editing the data

Everything lives in the clearly marked **DATA BLOCK** at the top of the
`<script>` in `suno-description-generator.html`. Adding a new category
object creates its tab automatically — no other code changes needed.

An entry is a string, or an object:

```js
{ text: "Long sustained sub notes", tags: ["sustained"], conflicts: ["staccato"], stackable: true }
```

## Regenerating from the element list

`elements.txt` is the source list ("Title — description" per line, grouped
under `## CATEGORY (n)` headings). `build.py` sorts every entry into 8
subgroups per category (Source, Tone, Movement, Articulation, Pattern,
Processing, Stereo & Mix, Evolution), marks layered/"with …" entries as
`stackable`, appends the suggested single-value categories
(Genre/Mood/Tempo/Key), and rebuilds the HTML:

```bash
python3 tools/suno-generator/build.py
```

To add a whole new category later: append a `## NAME (n)` section to
`elements.txt`, add it to the `ORDER` list in `build.py`, re-run.
(Warning: regenerating overwrites hand edits made directly in the HTML
DATA BLOCK — edit `elements.txt` instead if you plan to regenerate.)

## Assumptions made

- Your titles are the Suno tags; the descriptions after " — " are kept in
  `elements.txt` only (used to sort entries into subgroups).
- Subgroups were sorted automatically by keyword scoring; a few entries
  per category land in an approximate subgroup. Move any chip by editing
  its line in the DATA BLOCK.
- Genre / Mood / Tempo / Key starter entries are marked `// suggested`
  (they weren't in your list).
- Roll prefers `stackable` second entries to reach 260 chars, but falls
  back to any conflict-free entry that fits — short-titled categories
  (e.g. FX: "Laser zap") otherwise couldn't reach the 260–320 band.
- Conflict detection (sustained↔staccato, clean↔distorted, mono↔wide, …)
  is keyword-based; refine anytime via `tags`/`conflicts` on an entry.
