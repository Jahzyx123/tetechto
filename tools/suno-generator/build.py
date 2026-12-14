#!/usr/bin/env python3
"""
Build suno-description-generator.html from elements.txt + template.html.

- Parses "## CATEGORY (n)" sections and "1. Title — description" lines.
- Keeps your wording exactly (the part before the em dash).
- Sorts each entry into 1 of 8 subgroups by keyword scoring, so a roll
  picks one entry per subgroup and never stacks two contradictory traits.
- Marks layered / "with ..." entries as stackable (a subgroup may then
  contribute a 2nd entry during a roll).
- Appends Genre / Mood / Tempo / Key as single-value categories
  (marked // suggested because they were not in your list).

Usage:  python3 tools/suno-generator/build.py
Then open ../../suno-description-generator.html in a browser.
To add a category later: append a "## NAME (n)" section to elements.txt
and re-run this script — its tab appears with no other code change.
(Or just edit the DATA BLOCK directly inside the generated HTML.)
"""
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = HERE / "elements.txt"
TPL = HERE / "template.html"
OUT = ROOT / "suno-description-generator.html"

# ---------------------------------------------------------------- order/labels
ORDER = [
    # (source section, id, label, sentenceLead)
    ("BASS", "bass", "Bass", "bass"),
    ("SUB BASS", "sub-bass", "Sub Bass", "sub bass"),
    ("KICK", "kick", "Kick", "kick"),
    ("DRUM", "drums", "Drums", "drums"),
    ("HATS", "hats", "Hats", "hi-hats"),
    ("SYNTH", "synth", "Synth", "synth"),
    ("LEAD", "lead", "Lead", "lead"),
    ("BRASS", "brass", "Brass", "brass"),
    ("CORE", "core", "Core", "core groove"),
    ("ATMOSPHERE", "atmosphere", "Atmosphere", "atmosphere"),
    ("FX", "fx", "FX", "effects"),
    ("ARTEFACTS", "artefacts", "Artefacts", "artefacts"),
    ("DISTORTION AND TEXTURE", "distortion", "Distortion & Texture", "distortion and texture"),
]

# ------------------------------------------------------------ subgroup sorting
# Keyword axes. Title hits count x3, description hits x1.
# Tie-break priority: earlier axis wins (specific axes before generic tone).
AXES = [
    ("pattern", r"(16th|sixteenth|32nd|eighth-note|\b8th\b|triplet\w*|syncopat\w*|off-?beat|swung|\bswing\b|polyrhythm\w*|ghost|octave|arpegg\w*|gallop\w*|sequenc\w*|ostinato|broken-beat|broken beat|two-bar|every (?:8|16|4) bars|1/8|16ths?|three-note|double-time|half-time)"),
    ("articulation", r"(staccato|gated|gate|pluck\w*|stab\w*|sustained|legato|muted|\bmute\b|chopped|short|tight|punchy|percussive|snappy|bouncy|elastic|rubbery|damped|decay\w*|attack|transient|stutter\w*|retrigger\w*|spiky|sharp|chug\w*)"),
    ("movement", r"(rolling|glid\w*|portamento|slid\w*|pitch-?bend\w*|pitch-?div\w*|wobbl\w*|modulat\w*|\blfo\b|phas\w*|detun\w*|vibrato|tremolo|sweep\w*|drift\w*|morph\w*|wander\w*|beating|breathing|puls\w*|orbit\w*|circular|cyclical|loop\w*)"),
    ("processing", r"(distort\w*|overdriv\w*|saturat\w*|filter\w*|compress\w*|bitcrush\w*|bit-crush\w*|bit-crush|clip\w*|waveshap\w*|wavefold\w*|fuzz\w*|reverb\w*|delay\w*|echo\w*|flang\w*|chorus|tape|parallel|tube|overdrive)"),
    ("source", r"(\bsine\b|square|sawtooth|saw wave|\bsaw\b|frequency modulation|\bfm\b|analog|303|909|808|reese|wavetable|pulse-width|triangle|oscillator\w*|waveform|monophonic|one-oscillator|single note|one note|root note|subharmonic\w*|supersaw|unison|hoover|karplus|formant|granular|fm|supersaw)"),
    ("stereo", r"(stereo|wide|mono|center|centre|ping-?pong|panned|panning|spatial|width|dual|left|right|layer\w*|sidechain\w*|call-and-response|call-and-answer|duck\w*)"),
    ("evolution", r"(reverse|reversed|rising|\brise\b|riser|ascending|ascend\w*|descending|descend\w*|falling|pitch-dropping|build\w*|breakdown|crescendo|swell\w*|bloom\w*|fade|fading|outro|gradual\w*|slowly|over time|into the drop|before the drop|every 8 bars)"),
    ("tone", r"(dark|bright|warm|cold|gritt\w*|metallic|glassy|hollow|dusty|clean|round\w*|deep|thin|thick|fat|snarl\w*|growl\w*|woozy|rust\w*|liquid|crystalline|ethereal|moody|vintage|wood\w*|nasal|pure|soft|harsh|lo-?fi|minimal|sparse|aggressive|relentless|euphoric|ominous|hypnotic|massive|huge|cavernous|raw|industrial|grimy|buzzy|buzzing|murky|airy|dreamy|nostalgic)"),
]
AXIS_RES = [(name, re.compile(pat, re.I)) for name, pat in AXES]
AXIS_KEYS = [n for n, _ in AXIS_RES]  # tie-break priority order

GROUP_NAMES = {
    "default": {
        "source": "Source & Sound", "tone": "Tone & Texture",
        "movement": "Movement", "articulation": "Articulation",
        "pattern": "Pattern & Rhythm", "processing": "Processing & FX",
        "stereo": "Stereo & Mix", "evolution": "Evolution",
    },
    "bass": {
        "source": "Source & Waveform", "tone": "Tone & Character",
        "movement": "Movement & Glide", "articulation": "Articulation",
        "pattern": "Pattern & Rhythm", "processing": "Processing",
        "stereo": "Stereo & Mix", "evolution": "Evolution",
    },
    "kick": {
        "source": "Body & Source", "tone": "Tone & Weight",
        "movement": "Pitch & Movement", "articulation": "Attack & Decay",
        "pattern": "Pattern & Rhythm", "processing": "Processing",
        "stereo": "Space & Stereo", "evolution": "Evolution & Fills",
    },
}
# group display order follows the spec's Bass suggestion
GROUP_ORDER = ["source", "tone", "movement", "articulation", "pattern", "processing", "stereo", "evolution"]

STACKABLE_RE = re.compile(r"(layer|stack|blend|double|dual|hybrid|\bwith\b|\+)", re.I)


def score_axes(title, desc):
    t, d = title.lower(), desc.lower()
    return {name: 3 * len(rx.findall(t)) + len(rx.findall(d)) for name, rx in AXIS_RES}


def sort_entries(entries):
    """entries: list of dicts {text, desc}. Returns {axis: [entry,...]}."""
    for e in entries:
        e["scores"] = score_axes(e["text"], e["desc"])
        # best axis; ties broken by AXIS_KEYS priority
        e["axis"] = max(AXIS_KEYS, key=lambda a: (e["scores"][a], -AXIS_KEYS.index(a)))
        if e["scores"][e["axis"]] == 0:
            e["axis"] = None  # unclassified -> balanced later
    groups = {a: [] for a in AXIS_KEYS}
    unclassified = []
    for e in entries:
        (groups[e["axis"]] if e["axis"] else unclassified).append(e)

    n = len(entries)
    cap = math.ceil(n / 8) + 8
    # place unclassified into the least-filled group
    for e in unclassified:
        a = min(AXIS_KEYS, key=lambda k: len(groups[k]))
        e["axis"] = a
        groups[a].append(e)
    # enforce minimum 6 per group (borrow best-scoring from the largest group)
    for a in AXIS_KEYS:
        while len(groups[a]) < 6:
            donor = max(AXIS_KEYS, key=lambda k: len(groups[k]))
            if len(groups[donor]) <= 6:
                break
            cand = max(groups[donor], key=lambda e: e["scores"][a])
            groups[donor].remove(cand)
            cand["axis"] = a
            groups[a].append(cand)
    # enforce soft cap (move entries to their next-best under-cap axis)
    for a in AXIS_KEYS:
        while len(groups[a]) > cap:
            def best_alt(e):
                alts = [x for x in AXIS_KEYS if x != a and len(groups[x]) < cap]
                return max(alts, key=lambda x: e["scores"][x]) if alts else None
            cand = max(groups[a], key=lambda e: (best_alt(e) is not None and e["scores"][best_alt(e)]))
            alt = best_alt(cand)
            if alt is None:
                break
            groups[a].remove(cand)
            cand["axis"] = alt
            groups[alt].append(cand)
    for a in groups:
        groups[a].sort(key=lambda e: e["text"].lower())
    return groups


# -------------------------------------------------------------------- parsing
def parse_elements(text):
    cats = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^##\s+(.+?)\s*\(\d+\)\s*$", line)
        if m:
            current = m.group(1).upper()
            cats[current] = []
            continue
        m = re.match(r"^\d+\.\s*(.*)$", line)
        if m and current:
            body = m.group(1)
            parts = re.split(r"\s—\s", body, maxsplit=1)
            title = parts[0].strip()
            desc = parts[1].strip() if len(parts) > 1 else ""
            if title:
                cats[current].append({"text": title, "desc": desc})
    # dedupe by title (case-insensitive), keep first
    for k in cats:
        seen, uniq = set(), []
        for e in cats[k]:
            key = e["text"].lower()
            if key not in seen:
                seen.add(key)
                uniq.append(e)
        cats[k] = uniq
    return cats


# ------------------------------------------------- suggested single categories
SINGLES = [
    ("genre", "Genre", "genre", [
        "Peak-time techno", "Hard techno", "Melodic techno", "Acid techno",
        "Dub techno", "Industrial techno", "Hardgroove", "Minimal techno",
        "Schranz", "Trance-techno fusion",
    ]),
    ("mood", "Mood", "mood", [
        "Dark and hypnotic", "Ominous and cinematic", "Raw and industrial",
        "Euphoric and uplifting", "Dreamy and floating",
        "Relentless and aggressive", "Sparse and minimal",
        "Cosmic and futuristic", "Melancholic and emotional",
        "Underground and gritty",
    ]),
    ("tempo", "Tempo", "tempo", [
        "120 BPM", "125 BPM", "128 BPM", "130 BPM", "135 BPM",
        "140 BPM", "145 BPM", "150 BPM", "155 BPM", "160 BPM",
    ]),
    ("key", "Key", "key", [
        "Key of F minor", "Key of D minor", "Key of G minor",
        "Key of A minor", "Key of C minor", "Key of E minor",
        "Key of B minor", "Key of F# minor",
    ]),
]


def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def emit_category(cid, label, lead, mode, groups):
    """groups: list of (groupName, [entry,...]) where entry is str or dict."""
    lines = []
    lines.append("  {")
    lines.append(f'    id: {js_str(cid)},')
    lines.append(f'    label: {js_str(label)},')
    lines.append(f'    mode: {js_str(mode)},')
    lines.append(f'    sentenceLead: {js_str(lead)},')
    lines.append("    groups: [")
    for gname, entries in groups:
        lines.append(f'      {{ name: {js_str(gname)}, entries: [')
        for e in entries:
            if isinstance(e, dict) and e.get("stackable"):
                lines.append(f'        {{"text": {js_str(e["text"])}, "stackable": true}},')
            else:
                t = e["text"] if isinstance(e, dict) else e
                lines.append(f'        {js_str(t)},')
        lines.append("      ]},")
    lines.append("    ]")
    lines.append("  },")
    return lines


def main():
    parsed = parse_elements(SRC.read_text(encoding="utf-8"))
    out_lines = ["["]
    report = []
    for section, cid, label, lead in ORDER:
        entries = parsed.get(section, [])
        groups = sort_entries(entries)
        names = GROUP_NAMES.get(cid, GROUP_NAMES["default"])
        emit_groups = []
        report.append(f"{label} ({len(entries)}):")
        for axis in GROUP_ORDER:
            g = groups[axis]
            report.append(f"   {names[axis]:<22} {len(g)}")
            emit_groups.append((names[axis], g))
        out_lines += emit_category(cid, label, lead, "multi", emit_groups)
    for cid, label, lead, texts in SINGLES:
        out_lines.append("  // suggested starter entries (not in your list) — edit freely")
        out_lines += emit_category(cid, label, lead, "single", [(label, texts)])
    out_lines.append("]")

    template = TPL.read_text(encoding="utf-8")
    token = "/*__CATEGORIES__*/[]"
    assert token in template, "template placeholder not found"
    html = template.replace(token, "\n".join(out_lines), 1)
    OUT.write_text(html, encoding="utf-8")
    print("\n".join(report))
    print(f"\nWrote {OUT} ({len(html)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
