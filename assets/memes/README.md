# Newspaper Exclusive — Curated Reaction Meme Library

Add short (1.0s–2.8s), clean, copyright-safe/fair-use reaction clips here and register each entry in `manifest.json`.
`scripts/media_waterfall.py:pick_meme()` fails soft (returns `None`) when this library is empty and enforces a **5-video cooldown** so the same clip never repeats back-to-back.

## Supported Tags
- `shock` — sudden twist, unexpected number, jaw-drop moment
- `sarcasm` — ironic contradiction or eyebrow-raise reaction
- `laugh` — light comic relief beat (non-tragedy topics only)
- `plot_twist` — sudden reveal pivot
- `power` — decisive policy/geopolitical flex moment
- `facepalm` — obvious blunder, scam, or failure beat

## Entry Format (`manifest.json`)
```json
{
  "clips": [
    {
      "id": "shock_01",
      "file": "shock_01.mp4",
      "tags": ["shock", "plot_twist"],
      "duration_sec": 1.8,
      "source_note": "fair-use reaction cut",
      "safe_for_serious": false
    }
  ]
}
```
