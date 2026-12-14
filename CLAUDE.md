# CLAUDE.md: rules for coding agents in this repo

Read this file, then `docs/03-RISK-ENGINE.md` and `docs/04-API-SPEC.md`, before writing any code.

## Ground rules

1. **Docs are the spec.** If code and docs disagree, the docs win. If the docs are wrong, update the doc in the same change and log it in `docs/08-DECISIONS.md`.
2. **Correctness over features.** The brief says so. No extra features until every box in `TASKS.md` Phases 1 to 5 is ticked.
3. **Never invent API fields.** OpenRouteService and Open-Meteo field names must match their docs. When unsure, check the docs or a real response, then pin it in a test fixture.
4. **All risk logic is pure Python** in `backend/routing/risk/`. No HTTP calls and no Django imports there, so it is 100% unit-testable.
5. **External calls only in `backend/routing/services/`**, always through the cache layer, always with timeouts (10 s) and one retry. One documented exception: the ORS native-alternatives call gets 20 s and no retry, because ORS needs 10 to 12 s for it (D-26).
6. **Units:** store miles, mph, in/hr, lb and UTC everywhere internally. Convert only at the edges (ORS returns metres and seconds).
7. **Keep the API key server-side.** The frontend never calls ORS directly.

## Code style

- Backend: type hints everywhere, `ruff check` + `ruff format` (line length 100), dataclasses for domain objects, DRF serializers only at the view boundary.
- Frontend: TypeScript strict, function components, no `any`. One component per file. Map logic lives in `src/map/`, never inside form components.
- Names: `snake_case` in Python and JSON, `camelCase` in TS. The API client maps between them in one place (`src/api/mappers.ts`).
- No dead code, no commented-out blocks, no TODOs without a matching line in `TASKS.md`.

## Testing

- `pytest` must pass before any commit. Risk engine target: every threshold boundary covered (see the test matrix in `docs/03-RISK-ENGINE.md`).
- External APIs are mocked with recorded JSON fixtures in `backend/routing/tests/fixtures/`.

## Commit style

`feat(risk): ...`, `fix(map): ...`, `docs: ...`, `test: ...`. Small commits, one concern each.
