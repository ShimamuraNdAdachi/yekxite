# Development Guide

## Environment Configuration

- The `.env` file lives in the `backend/` directory and holds sensitive configuration (`DATABASE_URL`, `JWT_SECRET_KEY`, `ID_SECRET_SALT`, `OSS_ACCESS_KEY_ID/SECRET`, `OSS_BUCKET`, etc.); copy `backend/.env.example` and fill in the actual values.
- Non-sensitive configuration lives in `backend/config.yml` (chunk size, expiry time, etc.).

## Development Commands

- Start backend: `cd backend && uv run fastapi dev main.py`
- Frontend dev: `cd web && npm run dev`
- Frontend build: `cd web && npm run build`
- Frontend tests: `cd web && npm run test`
- Backend tests: `cd backend && uv run pytest`
- Type check: `cd web && npx tsc -b`
- Promote a user to admin: `cd backend && uv run python -m app.scripts.promote_user <user_name> admin`

## Notes

- Tests live in `backend/test/` and use Faker to generate test data; run with `uv run pytest`
- Frontend unit tests run on vitest with the node environment by default; DOM-based cases (hooks / components) declare `// @vitest-environment jsdom` at the top of the file (jsdom and @testing-library/react are installed) and use the `.test.tsx` suffix
- The frontend API response follows a unified format (details in `backend/app/schema/response/result_response.py`): `{ success, message, data?, detail? }`
- API prefix: `/api/v1/...`; see the [API reference](api.md) for the full list of endpoints
