# ForgeAI Frontend
React 19 + Vite + Tailwind. Uses native `fetch()` only; Axios is not installed.

## Run
```bash
npm install
copy .env.example .env
npm run dev
```
Open http://localhost:5173. On macOS/Linux use `cp .env.example .env`.

Backend URL defaults to `http://127.0.0.1:8000/api/v1`; configure `VITE_API_BASE_URL` in `.env` if needed. Ensure FastAPI CORS allows `http://localhost:5173` and `http://127.0.0.1:5173`.

Implemented: login/register, project dashboard/create/detail, document upload/list/delete, Gemini intake interview, and document semantic search. Agent definition generation, evaluation, optimization, and generic agent chat are not wired yet.
