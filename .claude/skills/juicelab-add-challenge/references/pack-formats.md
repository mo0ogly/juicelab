# Pack formats and locations

Read before writing or editing a briefing, hints, quiz or journal pack.

## Where the files live

| Pack | Source of truth (edit here) | Mirror | Visibility |
|---|---|---|---|
| Course catalogue | `overlay/frontend/src/assets/juicelab/selected_challenges.yml` | none: the `juice-shop/` copy is stale, do not sync it | public |
| Briefing | `overlay/frontend/src/assets/juicelab/briefing/<key>.yaml` | none (same reason) | public |
| Journal | `overlay/frontend/src/assets/juicelab/journal/<key>.yaml` | none (`juice-shop/` has no journal folder) | public |
| Hints | `overlay/data/juicelab-private/hints/<key>.yaml` | `juice-shop/data/juicelab-private/hints/` | private, served by `/api/juicelab/hint` |
| Quiz | `overlay/data/juicelab-private/quiz/<key>.yaml` | `juice-shop/data/juicelab-private/quiz/` | private, stripped by `getQuiz` |

The Docker image is built from `overlay/` (`scripts/apply-overlay.sh`). After
editing private packs, keep the mirror identical:
`diff -rq overlay/data/juicelab-private juice-shop/data/juicelab-private`.

UI strings of the overlay live in Juice Shop translation files
(`juice-shop/frontend/src/assets/i18n/*.json`, via `patches/juicelab-core.patch`).
Prefer bilingual fields in the packs when a new text is challenge content: it
avoids touching Juice Shop files.

## Briefing of a course challenge (template of 2026-11-14)

Course briefings carry no procedure: the test `dashboard/tests/test_learning_layer.py`
refuses `/api/`, `/rest/`, `/#/`, `<iframe`, `hidden input`, `#userId`.

```yaml
challenge_key: <key>
schema_version: juicelab.briefing.v2
mission_fr: "Dans le laboratoire local autorisé, étudie le défi « <name> ». <objectif>. Limite tes observations à l’instance prévue pour le TD."
mission_en: "In the authorised local lab, study the “<name>” challenge. <objective>. Keep observations within the instance provided for this course."
learning_objectives_fr: [<objectif propre au défi>, "Séparer ce qui est observé, ce qui est déduit et ce qui reste à vérifier."]
learning_objectives_en: [...]          # exactly 2 each
prerequisites_fr: [...]                 # exactly 2 each
prerequisites_en: [...]
deliverable_fr: "..."
deliverable_en: "..."
concepts:
  - { title_fr, title_en, body_fr, body_en }
```

Course texts are written in French with accents and typographic quotes. Copy an
existing course briefing (for example `basketAccessChallenge.yaml`) rather than
retyping the template.

Briefings outside the course keep the richer companion format (mission +
3-4 concepts with sources, see `.claude/rules/owasp-pedagogy-companion.md`).

## Journal

```yaml
challenge_key: <key>
journal_prompts:
  before_solve_fr / before_solve_en: ...   # required by the course test
  after_solve_fr / after_solve_en: ...
  defense_fr / defense_en: ...             # optional, since 2026-12-16
```

`defense_*` is shown after solving with a link to the native page
`#/coding-challenge/<key>` (Juice Shop 20.4.0). Add it only when
`data/static/codefixes/<key>*` exists; anchor the text on that challenge's
`<key>.info.yml` explanations, without giving away the correct fix.

## Hints

`schema_version: juicelab.hints.v2`, levels N1..N5, `cost_pct` exactly
5/10/20/35/50 (`HINT_COST_BY_LEVEL`, scoring service), `text_fr`, `text_en`,
`pedagogical_intent` naming a precise cognitive function. N5 is the full path,
replayed on a lab of the version students run (see verification.md).

## Quiz

`schema_version: juicelab.quiz.v2`, Q1..Q3, `type: multiple_choice`, 4
`options_fr` and 4 `options_en`, `correct` 0-3 (vary its position),
`explanation_fr/en`. Scoring in `routes/juicelab.ts:scoreQuiz` is strict
equality `ans === q.correct`: the answer must be the option index as a number.

Optional since 2026-12-16: `option_feedback_fr` / `option_feedback_en`, one
comment per option in the same order. A list whose length differs from the
options is ignored by the server. `scoreQuiz` returns the explanation and the
chosen option's comment after scoring only; `getQuiz` never sends them.
All 13 original course quizzes carry it; new course challenges should too.

## Markers

- Pack valid for one Juice Shop version only: header comment, for example
  `# Juice Shop 20.4.0-SNAPSHOT only` or `# Juice Shop 19.2.1 only`.
- Uncertain mechanics (companion rule): `[KILL_CHAIN_DOCUMENTED]`,
  `[KILL_CHAIN_PROBABLE]`, `[KILL_CHAIN_UNCERTAIN]`.
- No emoji, even when quoting Juice Shop source text.
