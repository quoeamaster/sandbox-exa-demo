# 009 · webapp · Clear output on new search

- **Service:** `webapp` (Vue 3, Pinia, Tailwind CSS v4)
- **Status:** Draft, waiting for approval
- **Type:** single PRD (one small PR, 2 files)
- **Depends on:** `008-webapp-download-report-button` (merged)

## Goal

Make it obvious that a new search is running, and that the output shown belongs to it. Today the previous
output stays on the page until the new answer arrives. Both look alike, so it is easy to miss the change, or
to read the old result as the new one.

## Scope

**In**
- Clicking **Search** removes the previous output at once, whether or not the form was changed.
- A "Searching…" box takes its place until the answer arrives.

**Out**
- Clearing the output when the form is only edited: the result stays readable until the next search.
- Cancelling a running search, a progress bar or timer.
- Bringing back an earlier result: that is the history view, now planned as PRD 010.

## Requirements

1. **On submit** the whole previous output disappears: summary box, download button, JSON response and
   "Request sent". This also covers submitting an unchanged form.
2. **While searching**, a neutral grey box with a spinner is shown where the summary box will appear, directly
   under the form:
   - `auto`: `Searching…`
   - `deep`: `Searching… deep mode can take a while.`
3. **When the answer arrives**, the green or red box replaces it, as today.
4. If the new search fails, the previous result does not come back: the page shows the error only.
5. Leaving the page during a search and coming back shows the "Searching…" box, or the result if it has arrived.
6. A form with errors cannot be submitted, as today, so it clears nothing.

The box is there because hiding alone would leave an empty area, which for a slow `deep` search looks as if
nothing happened.

## Files

```
webapp/src/stores/search.ts            # clear the last result on submit
webapp/src/views/CreateQueryView.vue   # the "Searching…" box
```

No API change, no new dependency.

## Acceptance criteria

- `npm run build` passes in `webapp/`.
- **Manual, by the owner** (the searches use Exa credits):
  - after a finished search, clicking **Search** again without changes removes the old output at once and shows
    the "Searching…" box, then the new result;
  - the same after changing the query, and in `deep` mode with its longer text;
  - with `search` stopped (no credits used), clicking **Search** replaces the old output with the red box.

## Decisions

Owner's answers, 2026-12-29:

- The "Searching…" box is added, instead of only hiding the output.
- If the new search fails, the previous result does not come back. The history view will give access to
  earlier searches.
- Number 009 is used for this change; the history view, first proposed as 009, becomes PRD 010.

## Open questions

- None.
