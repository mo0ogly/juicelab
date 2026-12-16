# Adding an existing challenge to the course

Read before any change to `selected_challenges.yml`. Never create a Juice Shop
challenge: only existing catalogue keys can join the course.

## Decisions owned by the teacher

1. **Each key**: ask the explicit question of hard rule 3 and wait for a yes
   per key. A vague answer ("others", "more") is not a yes: propose named
   candidates and ask again.
2. **Grading**: the diploma (`dashboard/parcours.py`) and the "whole course"
   badges count every key of the catalogue. Ask whether the new keys are
   distributed into the existing groups, form a new group, or stay outside the
   diploma (the last option needs dashboard and badge engine changes).

Decision of 2026-12-16: four keys distributed into the thematic groups and
counted (exposedMetrics, redirectCryptoCurrency -> group 1, weakPassword ->
group 2, registerAdmin -> group 3), commit `e5c910f`.

## Choosing candidates

Prefer keys that: exist in the 20.4.0 catalogue, are not `disabledEnv: Docker`
(or are enabled by `safetyMode: disabled` in `overlay/config/juicelab.yml`),
have reviewed hints and quiz, cover a category missing from the course, and
ship codefixes (enables the defense-in-code prompt). Exclude the FIXME
challenges marked BLOCKED (for example `csrfChallenge`) and AI/LLM challenges
unless a model backend is configured for class.

## Files to change together (one commit)

| File | Change |
|---|---|
| `overlay/frontend/src/assets/juicelab/selected_challenges.yml` | entry (`name_official`, `demi_journee`, `position`, `difficulty`, `category` from the 20.4.0 catalogue), renumber positions in the group, `total_challenges`, `last_updated`, header comment |
| `overlay/.../services/juicelab-badge-engine.service.ts` | same keys in the `DJn_KEYS` arrays, same order as the catalogue |
| `overlay/frontend/src/assets/juicelab/briefing/<key>.yaml` | course template (pack-formats.md) |
| `overlay/frontend/src/assets/juicelab/journal/<key>.yaml` | before/after prompts, `defense_*` if codefixes exist |
| private hints and quiz | check against 20.4.0 code, add `option_feedback_*`, mirror to `juice-shop/` |
| `dashboard/tests/test_learning_layer.py` | key count, per-group counts, the badge comment used as split marker |
| `dashboard/tests/test_diploma.py` | count of the real catalogue |
| `docs/PEDAGOGY-FR.md`, `docs/PEDAGOGY.md` | active course table, defense-in-code list |
| Obsidian card `JuiceLab.md` | decision, commit, open items |

Not updated automatically: the pilot kit (Word, PowerPoint in
`docs/pilote-juicelab/`) and the class recette. Record them as open items.

## Order of work

1. Read the 20.4.0 sources of each key: catalogue entry, solve condition
   (`grep -rn "challenges.<key>" routes lib server.ts`), codefixes info.
2. Replay N5 on a throwaway container (verification.md) before writing.
3. Generate the files with a script that checks YAML, unchanged existing
   entries and badge/catalogue order before writing anything.
4. Run the gates, update docs and the Obsidian card, commit.
