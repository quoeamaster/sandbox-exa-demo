# 011c · webapp · Manage output schemas

- **Service:** `webapp` (Vue 3, Tailwind CSS v4)
- **Status:** Approved (2026-12-29); clarified the same day after 011b was merged (rules 3, 7, 9, 10 and Files)
- **Parent:** `011-search-create-custom-output-schemas`
- **Depends on:** `011b-search-save-schemas-in-sqlite`
- **Type:** sub-PRD (one PR, about 8 source files)

## Goal

On the Create query page, the user creates an output schema in a popup, from a starter example or from a copy of
the selected schema, and can search with it right away. Saved schemas can be edited and deleted there too.

## Scope

**In**
- Four buttons next to the schema list: **New**, **Copy**, **Edit**, **Delete**; and the popup with a plain textarea for the JSON.
- Saved schemas in the list, told apart by their number.

**Out**
- Restoring a deleted schema, editing or deleting a built-in one, a visual field builder, a system prompt per schema (see parent).
- Syntax colours, line numbers or auto-complete in the textarea.

## Requirements

### Buttons

1. To the right of the **Output schema** list, four icon buttons with a tooltip and a label for screen readers:

   | button | icon | does | enabled for |
   |---|---|---|---|
   | **New schema** | plus | opens the popup with the starter example | always |
   | **Copy as new schema** | copy | opens the popup with a copy; saving creates a new schema | any selected schema |
   | **Edit schema** | pencil | opens the popup with the schema; saving updates it under the same number | saved schemas |
   | **Delete schema** | bin | asks first, then deletes | saved schemas |

   For a built-in schema, the tooltip of Edit and Delete says `Built-in schemas cannot be changed: copy it instead`.
   All four are disabled while the schemas are loading or could not be loaded.

2. **List:** a saved schema is shown with its number, e.g. `#12 · company_funding · Funding per company`, because
   names may repeat. Built-in schemas have no number. A search sends `schema_id` for a saved schema and
   `schema_name` for a built-in one.

### Popup

3. Fields:

   | field | new | copy | edit |
   |---|---|---|---|
   | **Name** | empty | `{name}_copy` | current value |
   | **Description** | empty | copied | current value |
   | **Recommended mode** | `auto` | copied | current value |
   | **Schema (JSON)** | starter example | copied, indented | current value, indented |

   The title says what Save will do: `New schema`, `New schema, copied from #12` or `Edit schema #12`. A name may repeat an
   existing one. Name and description stop at the limits of 011b (64 and 200 characters); a long name is shortened
   to make room for `_copy`.

4. Starter example, small but showing a text field and a list:

   ```json
   {
     "type": "object",
     "properties": {
       "summary": { "type": "string", "description": "Summary of the findings, at most 300 words." },
       "items": {
         "type": "array",
         "items": {
           "type": "object",
           "properties": {
             "name": { "type": "string" },
             "url": { "type": "string" }
           },
           "required": ["name", "url"]
         }
       }
     },
     "required": ["summary", "items"]
   }
   ```

5. A short help text under the textarea: at most 10 top-level fields and one nested object level; a `description` tells
   Exa what to put in a field; a `url` field gives the report its source links.
6. **The JSON is checked in two steps before anything is saved:**
   - **Syntax**, in the browser while typing: a missing `}`, a stray comma, unclosed quotes. The browser's message is
     shown under the textarea, and **Save** stays disabled until it is fixed.
   - **Structure**, by `search` on Save: known types, lists that declare `items`, the size limits, and the other rules
     of 011b. The message names the field, e.g. `articles[].price`.

   **Save** also needs a name and a description.
7. While saving, the button shows a spinner and cannot be pressed twice; the fields are locked and the popup cannot be
   closed, so the answer is always seen.
8. **On success** the popup closes, the list is loaded again, and the new or edited schema is selected, with its
   current JSON shown below the list. The rest of the form stays as it was.
9. **On failure** the popup stays open with everything typed, and shows the reason. If the
   schema was deleted meanwhile, e.g. in another tab, the text can still be copied out. If `search` or `report` gave no
   usable answer, the schema may have been saved anyway: the popup says so, because saving again could create it twice.
   In both cases the list behind the popup is loaded again.
10. It closes with **Cancel**, its close button and Esc. If something was changed, the browser first asks whether to
   discard it. A click outside does **not** close it, unlike the Source popup, so typed text is not lost by accident.
    Without a change it closes at once.
11. It has the look and fade of the Source popup of the History page. The shared frame moves into one component
    used by both; the Source popup behaves as before.

### Delete

12. The browser asks `Delete schema #12 · company_funding? Past reports are kept.` After a confirmed delete the list is
    loaded again and `None` is selected. The row stays in SQLite (011b), but the webapp has no way to bring it back.
13. If deleting fails, the reason is shown under the list. If the schema was already deleted, the list is loaded again.

## Files

```
webapp/src/components/SchemaEditorDialog.vue   # new: the form
webapp/src/components/ModalDialog.vue          # new: shared popup frame, taken from RecordSourceDialog
webapp/src/components/RecordSourceDialog.vue   # uses ModalDialog
webapp/src/views/CreateQueryView.vue           # the four buttons, numbers in the list, delete
webapp/src/stores/search.ts                    # save, update, delete; reload the list, select
webapp/src/api/search.ts, types/search.ts      # POST, PUT, DELETE /schemas; id, schema_id
webapp/src/api/client.ts                       # only a comment that is no longer true
```

No new dependency. The Vite proxy already covers `/schemas`.

## Acceptance criteria

- `npm run build` passes in `webapp/`.
- **Manual, by the owner**, with `search` and `report` running. Only the two searches use Exa credits:
  - **New schema:** save the starter example under a new name; it is selected in the list, and still there after
    reloading the page;
  - with `None` selected only **New schema** is enabled; with `article_key_facts` also **Copy**, which opens with all
    fields filled;
  - add `"sentiment": { "type": "string" }` to the article fields of the copy, save, search, and find `Sentiment` in
    the downloaded PDF;
  - search with the schema made from the starter example, and open its PDF;
  - remove a `}`: the message appears and Save is disabled;
  - an unknown type such as `"strng"`: the reason is shown and nothing typed is lost;
  - save two schemas with the same name: both are listed, with different numbers, and each shows its own JSON;
  - **Edit:** change a saved schema's name and JSON; the list shows the new values at once, under the same number;
  - **Delete:** cancel keeps it; confirm removes it from the list and selects `None`; it is still gone after reloading
    the page, and the row is still in SQLite;
  - a report made with the edited or deleted schema can still be downloaded from the History page;
  - Esc after a change asks before discarding; a click outside does nothing;
  - a query typed before opening the popup is still there afterwards;
  - the Source popup on the History page still opens, fades and closes in all three ways.

## Open questions

- None.
