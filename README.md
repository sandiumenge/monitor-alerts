# monitor-alerts

Checks the newest Marktplaats listings every 10 minutes (GitHub Actions) and sends a phone push (ntfy + a Telegram
channel per search) when one matches a rule. Each search is a *kind* in `kinds/`: big monitors (≥31"), big TVs
(≥50"), bikes for getting around Amsterdam and a pair of stereo speakers.

## How one run works

```
GitHub cron (every 10 min) ─► .github/workflows/alerts.yml ─► python3 -I alert.py run --cloud
  1 guard      quiet hours / paused after an HTTP error?                         alert.py
  2 fetch      per search: newest listings around each city of its "area"       kinds/base.py → hunt.py (3–6 s apart)
  3 parse      size, resolution, type, brand, damage … from the text            kinds/<name>.py
  4 reference  the percentile table of asking prices                            prices.py
  5 check      decision tree: rules → full description → AI → damage gate      checks.py (ai.py)
  6 message    the push text; distance to the nearest point of "distance_from"  message.py (places.py)
  7 send       ntfy + the search's Telegram channel                             notify.py
  8 save       seen / alerted listings                                          state.py
```

## One search = one JSON file

`kinds/<name>.json` declares everything about a search, so changing where or how it searches is a data change:

| key | meaning | example (speakers) |
|---|---|---|
| `area` | city centres to search around (`config.json` postcodes) and radius in km | `{"Amsterdam": 10}` |
| `distance_from` | the push shows the distance to the nearest of these points | `["home_amsterdam"]` |
| `telegram` | Telegram channel id | `"-100…"` |
| `search` | Marktplaats category ids and max price | `{"l1": 31, "l2": 38, "max_price": 300}` |
| `rules` | what to alert (keys in `Kind.match`) | `max_price`, `min_<field>`, `models` … |
| `value` | how fast it loses value (`age_rate`, `age_floor`, `year_default`) | |

Points: `home_amsterdam`, `home_utrecht`, `work`. Their coordinates are personal, so they live only in the
repository secret `ALERT_POINTS` (and locally in the gitignored `data/points.json`), never in the repo.

Logic a product needs of its own (parsing, new price, push lines) goes in `kinds/<name>.py` (`class Kind(base.Kind)`).
Shared settings (AI budget, Utrecht price factor, damage handling, quiet hours): `alerts.json` (see its `_help`).

## Facts, not guesses

The push only shows what the listing states, what the AI read from the text / photos, or the specs of a model it
identified with high confidence (`ai.verified`). Anything else is shown as unknown (`res ?`); a new price that is
our own estimate is marked `New ~€…`.

## Commands

- `python -I alert.py test`: every kind's rules against stored listings (no network).
- Actions → monitor-alerts → Run workflow: "test push" sends one sample per kind; "post" posts chosen listings.
- Pause: Actions → monitor-alerts → ⋯ → Disable workflow.
- Locally on Windows, `python -I alert.py run` also shows a Windows toast and keeps a full monitor database (`db.py`).

## Adding a kind

See `.claude/skills/add-kind/SKILL.md`: copy the closest `kinds/<name>.json`, set `area`, `distance_from`,
`telegram`, search and rules, then `python -I alert.py test`.
