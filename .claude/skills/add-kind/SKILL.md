---
name: add-kind
description: Add a new kind of product to the Marktplaats alerts (kinds/<name>.json + .py): find the category, sample and analyse the second-hand market, explain the price bands to the user, write the rules, test and ship. Use when the user asks to "add a search for X", "añade X", "busca también X" in monitor-hunt.
---

# Add a kind

The alerts (alert.py, GitHub Actions every 10 min) run every `kinds/<name>.json` the same way. A new product is a
new kind: data in the JSON, product logic in an optional `kinds/<name>.py` (`class Kind(base.Kind)`). Keep the push
format the same as the other kinds (title `P93 · €60 · …`, damage, spec, price and distance lines): tune what the
user dislikes through rules and parsing, never by redesigning the layout or the percentile.

## Steps

1. **Category.** One search request with `l1CategoryId` and a `query`; read `facets` → `RelevantCategories`
   (and `searchCategoryOptions`) for the l2 id. Check which attributes the category has (`attrs` of a few rows:
   type, brand, condition, …).
2. **Market sample** (scratchpad script, gitignored output `data/<name>_<date>.json`):
   - newest pages per city of the planned `area`, then Amsterdam split by price band
     (`attributeRanges[]=PriceCents:lo:hi`): the API stops at ~230 results per search;
   - when `limit=100` returns only 30, page with `limit=30` and `offset` steps of 30;
   - one request every 4–6 s, stop at the first HTTP error (ban risk); 20–40 requests is plenty.
3. **Analyse** (scratchpad): classify the rows (attribute `type` first, then title regex), list what to exclude
   (accessories, parts, wanted ads, other product families), brand tiers (top / mid / budget / unknown), then price
   quartiles per type × tier. Asking prices: `MIN_BID` is the minimum bid, the final price is usually higher.
4. **Explain to the user** (Spanish): what types exist, which fit their use, the price bands (P25 / P50 / P75 per
   type and tier), what a good deal is (≈ P25 of a good segment), what to check when buying.
5. **Kind files.** Start from the closest existing kind (`kinds/bike.json` + `bike.py`):
   label, plural, icon (an ntfy tag), topic, ai_product, order, url_hint (`/<l2 key>/`), **area** {city: km},
   **distance_from** [point names: home_amsterdam, home_utrecht, work], **telegram** (channel id: `alert.py tg_chats`),
   search {l1, l2, max_price},
   none (wanted ads, shops), value {age_rate, age_floor, year_default}, ai_fields / ai_damage, rules near P25.
   In the .py: parse (type, brand, tier, damage), prefilter (exclusions), new_price, facts / headline_bits /
   spec_bits / quality_dot, summary_cols, sample. Write regexes with the Write/Edit tools, never in a Bash heredoc
   (it collapses `\\`); validate JSON with `json.loads` before writing.
6. **Percentile reference.** Add only the new kind to `prices_ref.json` (load it, `prices.add` the sample rows of
   the new kind, save); do not rebuild the other kinds.
7. **Test.** `python -I alert.py test`: matches per rule on the sample, translated into alerts per day (sample days
   covered); render one push with `message.finish(r, "", K)` and check the title fits (`message.width` ≤ 35).
8. **Ship.** Commit (the repo is public: no postcodes, coordinates or the user's email), push,
   `gh workflow run alerts.yml`, `gh run watch`, check the log for the new kind. The first run alerts what already
   matches on the current page. Tell the user the ntfy topic to subscribe to: `<topic>-<id>` (same id as the others).
