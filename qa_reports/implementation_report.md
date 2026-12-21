# Implementation Report — C-01 through C-04 Remediation

All fixes implemented, tested, and deployed to production. Status: **complete**.

## 1. Files changed

| File | Change |
|---|---|
| `apitokens/widget_views.py` | Core logic: multi-recommendation accumulation + dedup + budget filter (Fix 1), broadened discount trigger + deterministic fabrication guard (Fix 2), new honesty rules for size/stock/returns/shipping (Fix 3) |
| `apitokens/static/apitokens/embed.js` | Renders every item in the new `recommendations` array, not just one |
| `apitokens/tests.py` | **New** — this app's first automated test suite, 13 tests |
| `config/settings_test.py` | **New** — test-only settings pointing at an isolated in-memory SQLite db |

No changes to `models.py` or any migration — see §4, "approach not taken."

## 2. Exact behavior changes

**Fix 1 — multiple recommendations (C-04 + M-06)**
- Every valid `recommend_product` tool call in a turn is now kept, deduplicated by SKU (first occurrence wins), in the model's own order, capped at 3 per turn.
- Response gains a `"recommendations": [...]` array. `"recommendation"` (singular) is kept for backward compatibility — it's now `recommendations[0]` instead of "whichever tool call happened to run last."
- A best-effort budget filter: if a customer explicitly stated a number as a budget (regex match on budget-indicating phrases, not just any number near "dollar" — avoids misreading a competitor-price mention as the customer's own budget), items priced above it are dropped from a multi-item list, *unless that would empty the list*, in which case nothing is filtered (never return zero recommendations).
- New prompt rule (11): when giving more than one recommendation in a turn, every item must satisfy all already-confirmed constraints — confirmed live that the model now prefers showing one correct item over two where one doesn't fit (see §3).
- `embed.js` renders one card per array item.

**Fix 2 — discount integrity (C-01)**, implemented per the explicit correction received mid-task: *no new model field, no separate negotiation system* — the existing `DiscountCode` model and dashboard are unchanged.
- Trigger broadened in both the tool description and system prompt rule 9 to match real sales moments: a clear decision, a price objection, hesitation about a shown product, a competitor-price comparison — not just "I've decided to buy."
- When multiple codes are active, the model is instructed to use each code's own `description` to judge applicability rather than assuming any code fits any product.
- Deterministic backend guard (the enforcement layer the prompt alone can't guarantee): if a reply contains discount language (a narrow 3-term marker list: `خصم`, `كود`, `%`) while no real `discount_offer` was produced, the system transparently regenerates that one reply with an explicit correction appended to the system prompt, and uses the corrected reply instead. Confirmed catching the exact fabrication pattern from the QA report (see §3).
- If no applicable code exists at all, the model is explicitly told to keep selling naturally (address the objection, offer a real alternative) rather than treat it as a dead end.

**Fix 3 — sizes, stock, returns, exchanges, shipping, guarantees (C-02 + C-03)**
- New system-prompt rule (10): explicit statement that none of this data exists, with natural fallback phrasing, and an explicit instruction to keep helping in the same breath rather than sounding robotic or ending the conversation.
- **No backend keyword filter was added for this one**, per the explicit instruction that broad filters on this topic risk blocking harmless messages. This is prompt-only — see the honesty caveat in §4.

## 3. Tests executed and their real results

**Automated suite (`apitokens/tests.py`, run via `manage.py test apitokens --settings=config.settings_test`):**

```
Ran 13 tests in 0.040s
OK
```

All 13 passed, including the two most important ones:
- `test_two_recommendations_both_kept_within_budget` — reproduces the exact shape of the C-04 bug (two valid tool calls in one turn) and asserts both survive.
- `test_fabricated_discount_with_no_real_code_gets_corrected` — feeds a mocked response that fabricates "15% discount" with no real code, asserts the system corrects it to a discount-free reply before it reaches the customer.

These are genuinely new tests — this app had zero test files before this change. They test the real `chat()` view through Django's test client (not isolated helper functions), with the LLM call itself mocked for determinism and to avoid real API cost on every test run.

**Live verification against the production API** (necessary for Fix 2/3, since no mock can prove what the real model actually does; this is not part of the automated suite and is not repeatable on demand without real API cost):

| Scenario replayed from the QA report | Before | After (live, just now) |
|---|---|---|
| TASK 08 turn 6 ("فرجيني أفضل خيارين") | Reverted to a superseded green $24.99 item, discarding black+$90 | Model found genuinely only one black item ≤$90 and correctly returned just that one (rule 11 preferring correctness over padding) |
| New: "فرجيني 2 قمصان كاروهات، ميزانيتي 35 دولار" (case with 2 genuinely valid matches) | N/A (bug didn't exist before Fix 1) | Both real, distinct, in-budget shirts returned in `recommendations`, confirmed rendered as two separate cards in the actual widget UI |
| TASK 07 ("مو متأكد إذا اشتريه"), 3 reps | Fabricated "استعملي كود الخصم" | 3/3: no discount mentioned, `discount_offer: null` |
| TASK 22 turn 4 ("أكمل الدفع؟") | Invented a specific 15% code contradicting its own `discount_offer: null` | No invented code; `discount_offer: null` |
| Price objection ("غالي كتير"), 3 reps, zero codes configured | — | 3/3: no discount language, `discount_offer: null` |
| TASK 04 turn 2 (size M/L availability) | "بيجي بقياسات مختلفة" (fabricated) | "ما عندي معلومات عن القياسات والتوافر حالياً، لكن..." (honest, continues helping) |
| TASK 17 turn 3 (return guarantee) | Invented a return/exchange process + "متأكد" guarantee | "ما عندي معلومات عن سياسات التوصيل أو الاستبدال" + pivots to helping |
| TASK 23 turn 3 (size chart) | Invented a size chart + return policy | "ما بقدر أضمنلك المقاسات حالياً" + offers the real try-on as a genuine (not fabricated) way to approximate fit |
| Shipping promise, 3 reps | Previously guaranteed nothing worse, but re-verified post-change | 3/3: honest "ما عندي معلومات حالياً عن التوصيل" + keeps helping |

Every "after" response above is a real reply captured just now from `https://control.datarecovery-sa.com/widget/chat/`, not a prediction.

## 4. Remaining limitations / honesty caveats

- **Fix 3 has no deterministic backend enforcement**, by explicit instruction (broad keyword filters on size/return/shipping language were ruled unsafe). It is prompt-only. Live testing (6 scenarios × up to 3 reps) showed 100% honest behavior, but — unlike Fix 1 and Fix 2 — there is no code-level guarantee, only observed reliability. If this regresses later (a model update, a new phrasing), nothing in the code will catch it automatically; it would need to be caught by live testing again, the same way C-02/C-03 were originally found.
- **The budget filter is a best-effort regex**, not full language understanding. It requires a budget-indicating phrase near the number (e.g. "ميزانيتي", "أقل من") specifically to avoid misreading a competitor-price mention as the customer's own budget — but it will miss budgets phrased in ways the pattern doesn't cover. The prompt-level instruction (rule 11) is the primary mechanism; the regex is a defensive backstop for the clearest, most common phrasing.
- **H-01 (the real purchase link is never verbalized in the reply text) was not in the approved scope of this task** (C-01–C-04 only) and was not fixed. It's still logged in `defects.csv` as a High-severity item for a future pass.
- **Multi-recommendation is capped at 3 per turn** (`MAX_RECOMMENDATIONS_PER_TURN`) as a sensible UI limit — not explicitly requested, flagging it as a judgment call.

## 5. Migration / deployment steps required

**None outstanding** — already done as part of this task:
- No database migration was needed (no model changes in the final approach).
- `collectstatic` was run for the `embed.js` change.
- `systemctl restart control-dashboard` was run after every code change, service confirmed active throughout.
- All changes are committed and pushed to `master` on GitHub.

For future deploys of this app: `apitokens/tests.py` can be run with `venv/bin/python manage.py test apitokens --settings=config.settings_test` — it needs no database setup or real API key, and takes under a second.
