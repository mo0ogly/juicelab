---
name: juicelab-add-challenge
description: Manage the JuiceLab pedagogical course for the M2 TD on top of OWASP Juice Shop. CRITICAL RULE - NEVER CREATE A NEW CHALLENGE. The TD reuses existing Juice Shop challenges listed in overlay/frontend/src/assets/juicelab/selected_challenges.yml (17 since 2026-12-16; always read the file). Use this skill whenever the user asks to "ajoute un challenge", "cree un challenge", "élargir le parcours", "modifie un challenge", "edite le pack", "fix le quiz du challenge X", "change les indices", "add a JuiceLab challenge", "edit a JuiceLab pack", or any work that touches the JuiceLab course - even if the user does not say the word "skill". The skill MUST refuse to create a new Juice Shop challenge entry, a new Angular route or a per-challenge component, and MUST NOT extend selected_challenges.yml without an explicit yes per key. Scope: existing pedagogical packs (briefing, hints, quiz, journal), the overlay UI, the dashboard and JuiceLab i18n keys.
---

# juicelab-add-challenge

Gates every action on the **JuiceLab course** so that an agent never silently
creates a challenge, a parallel route or a duplicate UI, and never changes the
course or its grading without the teacher's decision.

Origin: a session once expanded scope without asking ("j'ai pas demande de
refaire des challenges, j'ai demande de reprendre l'existant", 2026-05-09).
Updated 2026-12-16 after the course extension to 17 challenges: overlay paths,
v2 formats, verification against Juice Shop 20.4.0.

## Hard rules (BLOCKING)

| # | Rule | Enforcement |
|---|---|---|
| 1 | **No new Juice Shop challenge.** Never add an entry to `data/static/challenges.yml` (OWASP upstream, read-only). | Refuse; propose the closest existing key. |
| 2 | **No new Angular route** for a challenge. Documented exceptions: `path: 'juicelab'` (course panel) and `path: 'cabinet'` (hidden trophy room). The native `#/coding-challenge/:challengeKey` page of Juice Shop 20.4.0 is linked, not added. | Refuse unless the user approves and the route is recorded here. |
| 3 | **No new entry in `selected_challenges.yml`** without an explicit yes per key to: *"Le challenge `<key>` n'est pas dans le parcours. Tu veux qu'on l'ajoute pour de bon ? (oui/non)"*. A vague "others" is not a yes. Also ask how the key counts in the diploma. | Block until each yes and the grading decision. |
| 4 | **No new component** under `juicelab-overlay/` for a single challenge; the generic components take a `challengeKey` input. | Reuse the existing components. |
| 5 | **No fork of Juice Shop UI files** beyond the documented patches (`patches/juicelab-core.patch`). Prefer pack content over new Juice Shop translation keys. | Refuse; propose the overlay path. |
| 6 | **No unverified claim** in a pack: every route, condition or payload is checked against the 20.4.0 code, and N5 is replayed on a throwaway container. | Mark the claim `[KILL_CHAIN_PROBABLE]`/`[KILL_CHAIN_UNCERTAIN]` or remove it. |

## Allowed scope

| Action | Where (source of truth) |
|---|---|
| Course catalogue and badge keys | `overlay/frontend/src/assets/juicelab/selected_challenges.yml`, `overlay/.../services/juicelab-badge-engine.service.ts` (rule 3 first) |
| Briefing, journal | `overlay/frontend/src/assets/juicelab/{briefing,journal}/<key>.yaml` |
| Hints, quiz | `overlay/data/juicelab-private/{hints,quiz}/<key>.yaml`, mirrored to `juice-shop/data/juicelab-private/` |
| Walkthroughs | `overlay/data/juicelab-private/walkthroughs/<key>.md` |
| Overlay UI | `overlay/frontend/src/app/juicelab-overlay/` (copy to `juice-shop/frontend/src/app/juicelab-overlay/` only to build or check types) |
| Overlay server route | `overlay/routes/juicelab.ts` (copy to `juice-shop/routes/`) |
| Dashboard | `dashboard/` |
| i18n keys | `juice-shop/frontend/src/assets/i18n/{en,fr_FR,pt_BR}.json`, prefix `JUICELAB_*`, via `patches/juicelab-core.patch` |

## Procedure on every invocation

1. Read `overlay/frontend/src/assets/juicelab/selected_challenges.yml`; never
   rely on a remembered count.
2. Key not in the course: apply rule 3, then follow
   [course-extension.md](references/course-extension.md).
3. Confirm the exact change with the user before any edit.
4. Edit only the allowed paths; formats in [pack-formats.md](references/pack-formats.md).
5. Run the gates and replays of [verification.md](references/verification.md).
6. Update the docs concerned (`docs/PEDAGOGY*.md`, `docs/HINTS-REVIEW-20261116.md`)
   and the Obsidian card `JuiceLab.md` in the same increment.
7. Respect `.claude/rules/programming.md` (zero hardcoding, placeholder, emoji)
   and `.claude/rules/owasp-pedagogy-companion.md` for packs outside the course.

## References (load only what the task needs)

| File | When |
|---|---|
| [references/pack-formats.md](references/pack-formats.md) | Writing or editing a briefing, journal, hints or quiz; locations and mirrors |
| [references/course-extension.md](references/course-extension.md) | Adding an existing challenge to the course; files to change together |
| [references/verification.md](references/verification.md) | Gates, 20.4.0 version trap, throwaway container replays, delegation, commits |
| [references/runtime-contracts.md](references/runtime-contracts.md) | Coach tabs, trophy room, bridge, overlay traps, proof and scoring, dashboard routes, env vars, CTF flow, cohort id policy |

## Anti-patterns from past failures

- A pack for a key absent from the catalogue: the route returns 404 and the
  student sees nothing.
- "Improved" content when only a UI fix was asked.
- A per-challenge Angular route ported by hand.
- Editing `data/static/challenges.yml` to register a challenge.
- Trusting a green check that tested nothing (root `tsconfig.json`, a
  balayage of code lines that missed keys not ending in `Challenge`).
- Hints written against the 19.2.1 checkout while students run 20.4.0.
