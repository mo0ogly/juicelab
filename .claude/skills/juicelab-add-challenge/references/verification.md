# Verification gates and replays

Read before declaring a pack, a course change or an overlay change done.

## Version trap

Students run the Docker image `juicelab:latest` (Juice Shop 20.4.0-SNAPSHOT,
check with `/rest/admin/application-version`). The `juice-shop/` checkout of
the workspace is 19.2.1. A 20.4.0 source tree is kept in
`.swarm-fixtures/juice-recette-20261114/v20/shop` (read-only reference).
Check every line number and solve condition against 20.4.0; several hints
cited 19.2.1 lines, and `svgInjectionChallenge` changed target between versions.

## Pack gates

- `yaml.safe_load` on every edited file; existing fields unchanged when only
  adding fields (compare parsed before/after).
- Hints cohort 5/10/20/35/50; quiz 3 questions x 4 options, `correct` 0-3,
  feedback lists aligned with options.
- Pairwise text similarity between new packs below 0.40 (difflib ratio).
- Files below 800 lines; no emoji; no `/api/`-style procedure in course briefings.
- Mirror check of private packs (pack-formats.md).

## Code gates

- Dashboard: `python -m pytest dashboard/tests` with a venv that has the
  requirements and PyYAML. `dashboard/tests/conftest.py` puts pytest temp dirs in
  `.swarm-fixtures/pytest-dashboard`; still set `TMPDIR` for other temp files.
- Frontend type check: `npx --no-install tsc --noEmit -p src/tsconfig.app.json`
  from `juice-shop/frontend`. The root `tsconfig.json` is a solution file that
  compiles nothing: a green result there proves nothing.
- Frontend build: `npx --no-install ng build --configuration production
  --output-path <fixture dir>` so that no existing `dist/` is overwritten.
- Server type check: `npx --no-install tsc --noEmit -p tsconfig.json` from
  `juice-shop/` (includes `routes/juicelab.ts`).

## Where outputs go

Temporaries, recette outputs and evidence go to SWARM2 (decision of
2026-12-16): `/run/media/fpizzi/SWARM2/swarm-evidence/juicelab-<date>/` and
`/run/media/fpizzi/SWARM2/tmp/juicelab-<date>/`. Check the mount first (ext4 rw,
UUID 569185ea-9043-4407-a987-83c4bb83ac22) and stop if it is absent; no silent
local fallback. Keep locally only what versioned docs cite, plus an index with
the restore command. Docker storage stays local.

## Replays on a throwaway container

- `docker run -d --name <unique> -p 127.0.0.1:<port>:3000 juicelab:latest`,
  wait for `/rest/admin/application-version`, check
  `/api/Challenges/?key=<key>` before and after, then `docker rm -f`.
  Never use the running `juicelab-demo` for state-changing replays.
- Juice Shop resets its database on every start: register the test user again
  after a restart.
- To test an overlay route change without rebuilding the image, transpile
  `routes/juicelab.ts` (`tsc --module commonjs --target es2020 --esModuleInterop`)
  and `docker cp` it to `/juice-shop/build/routes/juicelab.js` before start.
- Always run a negative witness (old payload, ignored User-Agent, no token)
  next to the positive case.

## Delegation

Drafting agents may be stopped by the model's security safeguards on offensive
topics (infrastructure, passkey drafts were stopped on 2026-12-16). Do not redo
a stopped agent's work in the same conversation; report it to the teacher
(Cyber Verification Program, Defense access). Always re-check a delegated
pack yourself: facts against code, gates above, "to verify" leftovers.

## Commits

Commit with explicit file lists. In `juice-shop/`, the checkout carries
changes that are not ours (CRLF noise, four real files): add only our files and
check `git diff --cached --name-only` before committing. No push without a
request.
