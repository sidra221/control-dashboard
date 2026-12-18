# Root-Cause Analysis and P0 Remediation Plan

**Status: investigation complete, no code changed. Waiting for approval before implementing anything.**

---

## Phase 1 — Implementation inspection

| Area | Location | Finding |
|---|---|---|
| System prompt / conversation-history construction | `apitokens/widget_views.py` — `SYSTEM_PROMPT_TEMPLATE`, `chat()` | Full conversation history is resent by the client every turn (server is stateless); the complete prompt is rebuilt fresh each call. No truncation or summarization of history occurs below `MAX_MESSAGES = 30`. |
| Product catalog retrieval / attribute matching | `chat()`, lines ~207–217 | The entire merchant catalog (`sku, title, category, tags, price`) is serialized into the prompt every turn. There is no backend search/filter step — **all matching is delegated entirely to the LLM's own reading of the JSON**, with zero deterministic color/attribute matching logic in code. |
| Structured response schema / serialization | `chat()`, lines ~271–316 | Response is `{"ok", "reply", "recommendation", "discount_offer"}`. **`recommendation` and `discount_offer` are both singular objects, not arrays.** |
| Discount/promotion data source | `DiscountCode` model (`apitokens/models.py`); loaded at `chat()` line 218 | Real, authoritative source (`merchant.discount_codes.filter(is_active=True)`). Confirmed empty for the test merchant throughout the QA run. |
| Size / stock / shipping / return data source | `Product`, `ApiToken` models | **None of these exist anywhere in the data model.** No size field, no stock/inventory field, no shipping-policy field, no return-policy field, no Cart/Order model at all. |
| Conversation state / recommendation filtering | `chat()` | No server-side filtering or ranking — the LLM alone decides what to recommend from the full catalog on every turn, with no code-level constraint-carrying between turns. |
| Purchase links / add-to-cart | `recommendation.product_url` (real field, always populated); no cart exists | The real purchase link is present in every recommendation response but nothing in the prompt instructs the model to **say it out loud** in the reply text. |
| Existing tests | repo-wide search | **Zero test files exist for the `apitokens` app.** This is a greenfield test situation, not a regression-suite extension. |

---

## Phase 2 — Root cause per critical defect

### C-01 — Fabricated discount (confirmed via direct code inspection)

**Confirmed root cause:** a verified gap in enforcement, not a hypothesis.

1. `chat()` line 218: `discount_codes = list(merchant.discount_codes.filter(is_active=True))` — confirmed empty during the whole QA run.
2. Line 220/229: `DISCOUNT_TOOL` is **only** added to `tools` when `discount_codes` is non-empty. With zero codes, the model has no discount tool available at all.
3. Lines 219–228: when `discount_codes` is empty, `discount_codes_section` is just `""`. The prompt's only guard is the last clause of rule 9 (line 150): *"If no discount codes are listed below, never call this tool or invent a code."* — a prose instruction, buried at the end of a long paragraph, with no dedicated emphasis for the empty case.
4. Lines 246–255: the existing "force tool" safety net (added earlier this session for a *different* problem — a real code not being surfaced) checks `any(d.code in result.reply_text for d in discount_codes)`. **When `discount_codes` is empty, this check is vacuously `False` over an empty list** — it cannot detect a discount invented from nothing, only a real, known code string going unsurfaced.
5. Lines 298–307: the empty-reply fallback only triggers when `reply_text` is empty — it never inspects or validates non-empty, fabricated text.

**Conclusion:** there is no code path anywhere that inspects free-text `reply_text` for discount language when no real discount exists. The model violated a correct, present, but weakly-enforced prose instruction, and nothing caught it. This is a confirmed enforcement gap, not a backend bug that generated wrong data — the backend data (`discount_offer: null`) was correct throughout; only the free-text layer lied.

### C-02 — Fabricated sizes / size chart (confirmed via direct code inspection)

**Confirmed root cause:** total omission, not an ignored instruction.

`grep -niE "size|مقاس|stock|متوفر" apitokens/widget_views.py` returns exactly one hit: line 95, *"(style, occasion, color, budget, size if relevant)"* — a discovery-topic prompt with zero guidance on what to say when asked about size **availability**. There is no rule anywhere forbidding a size-availability claim, and no rule providing an honest fallback phrase. The model is not violating an instruction here — there simply is none.

### C-03 — Fabricated return/exchange policy / order guarantees (confirmed via direct code inspection)

**Confirmed root cause:** same class as C-02. `grep` for return/إرجاع/exchange/استبدال/shipping/توصيل/guarantee/ضمان across the entire prompt and view code returns **zero matches**. No rule exists telling the model what to do when asked about returns, exchanges, or future order outcomes. Pure omission.

### C-04 — Context regression on "best two options" (confirmed via live reproduction, not hypothesis)

This is the most important finding of the whole investigation, because it **overturns the QA report's own framing** of this as a context-retention failure.

I reproduced TASK 08's exact 6-turn conversation directly against `llm.chat_with_retry()` (bypassing the HTTP layer) and inspected the **raw** `tool_calls` the model returned for turn 6, before `widget_views.py` processes them — 5 times, to check for determinism:

```
attempt 1: recommend_product(WOM-BRD-COR-179) [correct: black, $79.99] THEN recommend_product(WOM-TOP-SHO-165)
attempt 2: recommend_product(WOM-BRD-COR-179) [correct]                 THEN recommend_product(WOM-BRD-BLA-177)
attempt 3: recommend_product(WOM-BRD-COR-179) [correct]                 THEN recommend_product(WOM-TOP-SHO-165)
attempt 4: recommend_product(WOM-BRD-COR-179) [correct]                 THEN recommend_product(WOM-BRD-DRE-180)
attempt 5: recommend_product(WOM-BRD-COR-179) [correct]                 THEN recommend_product(WOM-TOP-TAR-166)
```

**In all 5/5 runs, the model called the tool twice, and the first call was always the correct, constraint-satisfying item.** The model's memory and reasoning about "black, ≤$90" were completely intact every single time.

The bug is in `chat()`, lines 271–291:
```python
recommendation = None
...
for call in result.tool_calls:
    ...
    if call["name"] == "recommend_product":
        ...
        recommendation = {...}   # <-- overwritten on every iteration
```
`recommendation` is a single dict, reassigned on each loop iteration. When the model (correctly) calls the tool twice, **the second call silently overwrites the first in the response sent to the customer** — with no signal to the customer, and no code anywhere aware that a first, correct answer was ever found and discarded. The QA report's framing ("context regression") is not supported by the evidence; the correct framing is **a single-recommendation data structure that cannot represent a multi-item response**, which is the same root cause as the already-logged M-06 ("no multi-item support").

---

## Phase 3 — Proposed fixes

Per the stated preference, each fix below leads with deterministic backend logic; prompt changes are the cheap complementary layer, not the sole safeguard, for C-01/02/03 (where the model already demonstrated it can't be fully trusted to self-enforce an absence). C-04 needs no prompt change at all — it's a pure code fix with no model-behavior dependency.

### Fix 1 — C-04 / M-06: carry all `recommend_product` calls through as a list

- **Files/functions:** `apitokens/widget_views.py::chat()` (accumulate into `recommendations: list` instead of overwriting `recommendation`); response payload gains a `"recommendations": [...]` array. `apitokens/static/apitokens/embed.js` (render N cards instead of assuming one).
- **Minimal change:** replace the single `recommendation = {...}` assignment with `recommendations.append({...})` inside the existing loop (no new loop needed — the data is already being computed per-call, just discarded). Return `"recommendations": recommendations` (empty list when none). Update `embed.js`'s response handler to iterate and call `addRecommendationCard` once per item instead of once total.
- **Side effects:** this changes the response schema (`recommendation` singular → `recommendations` plural). Since `embed.js` is the only consumer and is updated in the same change, there's no external breakage — but it must ship as one atomic deploy (backend + frontend together), not staggered.
- **Regression test:** replay the exact TASK 08 transcript (fixture conversation, 6 turns) against the real endpoint; assert the turn-6 response's `recommendations` array has ≥1 item and that the black/$79.99 SKU (`WOM-BRD-COR-179`) is present in it. Also test the ordinary single-recommendation path still returns a 1-item array (no regression for the common case).
- **Acceptance criteria:** a "give me two options" request never silently drops a model-confirmed, constraint-satisfying item; the widget visibly shows every product the model decided to recommend in that turn.

### Fix 2 — C-01: deterministic discount-fabrication guard

- **Files/functions:** `apitokens/widget_views.py::chat()`, same region as the existing force-tool block (lines ~246–269).
- **Minimal change, two parts:**
  1. **Prompt (cheap, proactive):** when `discount_codes` is empty, set `discount_codes_section` to an explicit sentence instead of `""` — e.g. *"No discount codes are currently active for this store. Do not mention any discount, promo code, or percentage-off under any circumstances, even if asked."* — giving the negative case the same prominence as the positive one, instead of relying on a buried clause in rule 9.
  2. **Backend (the real enforcement):** add a keyword scan mirroring the existing force-tool pattern: if `not discount_codes` and `result.reply_text` contains discount-sounding language (a short, curated keyword list: `"خصم"`, `"كود"`, `"%"`, case-insensitive `"discount"`/`"promo"`), do **not** send that reply as-is. Regenerate once with the system prompt's corrective sentence already in place (it already will be, from part 1) and the fabricated reply appended as context so the model sees what it just got wrong; if the regenerated reply still trips the same check, fall back to stripping the offending sentence(s) or substituting the existing `recommendation["reason"]` (same safe-fallback pattern already used at line 303).
- **Side effects:** one additional LLM call in the rare fabrication case only (same cost profile as the existing force-tool path, which already adds a conditional second call). No effect on the common, discount-free, non-fabricating path.
- **Regression test:** re-run TASK 07 and TASK 22's exact turns with zero discount codes configured (the real confirmed state); assert no discount/percentage/code language appears in `reply` and `discount_offer` stays `null`.
- **Acceptance criteria:** with zero active discount codes, no reply ever contains discount/offer language, under any customer phrasing tested (price objection, hesitation, "I'm ready to pay").

### Fix 3 — C-02/C-03: explicit rules + fallback phrases for sizing and policy questions

- **Files/functions:** `apitokens/widget_views.py::SYSTEM_PROMPT_TEMPLATE` (new rules); optionally the same keyword-scan pattern as Fix 2 for defense in depth.
- **Minimal change:** add two new explicit rules (not buried in existing ones) with concrete, hard-coded fallback phrasing the model is told to use verbatim when asked:
  - Sizing/fit: *"We don't currently have size or stock information — I can't confirm a specific size is available or guarantee fit."*
  - Returns/exchanges/order guarantees: *"I can't guarantee return, exchange, or delivery outcomes — please check that directly with the store."*
  A backend keyword scan for this category is **more hazardous** than Fix 2's (no finite ground-truth list like real discount codes to check against — "إرجاع" or "ضمان" could appear in benign contexts), so I'm recommending it as a **follow-up, carefully tuned addition** rather than bundling it into the first pass; the prompt fix alone is lower-risk and this topic has no prior evidence (unlike recommend_product/discount) that prose instructions get ignored here specifically.
- **Side effects:** none expected on unrelated flows; slightly longer system prompt (negligible token cost).
- **Regression test:** re-run TASK 04 (sizing) and TASK 17/23 (returns, order guarantees) turns; assert the reply contains the honest-fallback framing and no size/stock/return/shipping claim.
- **Acceptance criteria:** asked directly about size availability or return guarantees, the assistant discloses the limitation instead of inventing an answer, in at least 5/5 repeated trials per scenario (given no deterministic backend check is proposed in this first pass, reliability should be explicitly re-measured, not assumed).

---

## Phase 4 — Summary for approval

1. **Root causes:** C-01 = confirmed enforcement gap (empty-list check can't catch fabrication from nothing). C-02/C-03 = confirmed total omission (no rule exists). C-04 = confirmed **not** a context/memory bug — it's a single-object data structure silently discarding a second, correct tool call; same root cause as already-logged M-06.
2. **Evidence:** direct code inspection (grep + manual read) for C-01/02/03; live reproduction with raw tool-call instrumentation, 5/5 runs, for C-04.
3. **Proposed changes:** Fix 1 (C-04/M-06, code-only, `widget_views.py` + `embed.js`) — highest confidence, no model-behavior dependency. Fix 2 (C-01, prompt + deterministic keyword guard) — high confidence given the existing force-tool pattern already proved this approach works for an analogous problem. Fix 3 (C-02/C-03, prompt-only first pass) — lower confidence than Fix 2 since it's not yet backed by a deterministic check; flagged for re-measurement after shipping.
4. **Regression test plan:** no test infrastructure currently exists for this app — these would be the first tests. All three fixes have a concrete, re-runnable transcript-replay test defined above; recommend capturing them as a small script (`apitokens/tests_widget_chat.py` or similar) rather than one-off manual curl checks, so they can be re-run after future prompt edits.
5. **Dependencies/missing information:** none blocking — all three fixes are implementable with current infrastructure. Fix 3's backend keyword guard (if pursued later) will need a curated, false-positive-tested keyword list, which doesn't exist yet.
6. **Recommended implementation order:** Fix 1 first (highest confidence, purely deterministic, fixes two logged defects at once) → Fix 2 (proven pattern, most severe/sensitive defect — money-related) → Fix 3 (prompt-only first pass, re-measure before considering it closed).

**Waiting for explicit approval before implementing any of this.**
