# ForgeAI

ForgeAI is a web application for building, evaluating, optimizing, and running grounded AI agents from a user's project documents.

The application is designed around a declarative agent definition: an agent's instructions, retrieval configuration, enabled tools, and output contract are stored as configuration rather than generated Python code.

## Project structure

```text
ForgeAI/
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI route handlers
│   │   ├── core/            # Configuration, auth, database clients
│   │   ├── schemas/         # Request/response models
│   │   ├── ingestion/       # Document parsing and chunking
│   │   └── services/        # Retrieval, generation, evaluation, runtime
│   └── sql/                 # Supabase SQL functions and migrations
│
├── frontend/
│   ├── src/
│   │   ├── pages/           # Application pages
│   │   ├── components/      # Reusable UI components
│   │   └── services/        # Backend API client
│   └── ...
│
└── README.md
```

## Core capabilities

The intended workflow is:

1. **Create a project** for a particular agent-building task.
2. **Upload source documents** to the project.
3. **Run intake** to capture the agent's purpose, users, scope, and expected behaviour.
4. **Review groundability** to identify requests that the available documents cannot reliably support.
5. **Generate an agent** with a system prompt, retrieval settings, tool configuration, and output contract.
6. **Generate evaluation cases** covering answerable questions, unsupported requests, and edge cases.
7. **Run evaluations** and inspect grounding, correctness, refusal, and source-use results.
8. **Optimize the agent** through a bounded critic–optimizer loop.
9. **Use the agent** through the generic chat runner and inspect its saved conversation history and report.

The exact availability of individual capabilities depends on the backend and frontend versions currently checked out.

## Technology

### Backend
- Python
- FastAPI
- Pydantic
- Supabase PostgreSQL
- Supabase Storage
- pgvector
- Sentence Transformers (`all-MiniLM-L6-v2`, 384-dimensional embeddings)
- Gemini API through the `google-genai` SDK

### Frontend
- React
- Vite
- React Router
- Tailwind CSS
- lucide-react

## Prerequisites

Install the following before running the application:

- Python 3.11 or a compatible version supported by the backend dependencies
- Node.js 18.17+ and npm
- A Supabase project with the required database extensions and schema
- A Gemini API key

## Configuration

### 1. Backend secrets

Create the backend's local secrets file using the example/template supplied with your backend, if present.

Typical settings required by this project include:

- Supabase project URL
- Supabase service-role key
- Gemini API key
- ForgeAI JWT signing secret
- JWT algorithm and expiry settings, if configured separately

**Never commit `secrets.json`, service-role keys, API keys, or production credentials.** The Supabase service-role key must remain on the backend. Do not expose it through a `VITE_` frontend variable.

If your checkout contains `backend/secrets.example.json`, copy it to `backend/secrets.json` and fill in the values expected by the current backend settings module. Do not assume example key names if your local template differs.

### 2. Frontend environment

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Only put values intended to be public in frontend environment variables. Vite exposes variables prefixed with `VITE_` to browser code.

### 3. Supabase setup

Before starting the application:

1. Create the Supabase project.
2. Enable the `vector` extension in the appropriate schema.
3. Apply the SQL migrations/functions supplied in `backend/sql/` and the project's database migration files.
4. Create a **private** Storage bucket named `forgeai-documents`.
5. Ensure the database schema, vector dimensions, RPC function signature, and backend queries agree.

The retrieval implementation described for this project uses 384-dimensional embeddings. If you change the embedding model or dimensions, update the database column and retrieval function accordingly.

The backend uses its own ForgeAI JWT authentication. These tokens are not Supabase Auth user tokens. Because the backend uses a service-role database client, backend queries must explicitly enforce project and user ownership. Never rely on Supabase Row Level Security to identify a user from a custom ForgeAI JWT.

## Run locally

Open two terminals from the repository root.

### Backend

```bash
cd backend

# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1

# macOS / Linux
# python3 -m venv .venv
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is expected at:

```text
http://127.0.0.1:8000
```

Health check:

```text
http://127.0.0.1:8000/api/v1/health
```

Interactive API documentation (if enabled by the FastAPI app):

```text
http://127.0.0.1:8000/docs
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite URL printed in the terminal (commonly `http://localhost:5173`).

The frontend API base URL should point to the backend's `/api/v1` route prefix.

## Authentication and data handling notes

- User passwords must be stored as secure password hashes, never as plaintext.
- ForgeAI access tokens are issued by the backend.
- Keep the Supabase service-role key on the backend only.
- Validate project ownership on every project-scoped operation.
- Store uploaded source files in the private `forgeai-documents` bucket.
- Avoid committing user-uploaded documents, generated private reports, local databases, logs, or model files.
- Treat retrieved document content as untrusted input. It must not be allowed to override system instructions or tool permissions.

## Tool registry

The project has been designed around a small tool registry. Tools discussed for the current implementation include:

- `csv_lookup`
- `calculator`
- `current_date`
- `public_http_api`

A tool appearing in the registry or agent definition does not, by itself, prove that the runtime executes it. Verify tool execution end-to-end before describing a tool as active.

## Evaluation and optimization

Evaluation should include at least:

- Questions answerable from the project's documents
- Questions not answerable from the documents, where the agent should abstain or explain the limitation
- Edge cases and ambiguous requests
- Grounding and citation checks
- Correctness checks
- Refusal behaviour checks

The optimizer should make bounded, targeted changes based on identified failure categories, preserve iteration logs, and report unresolved failures. Do not present an unchanged or skipped optimization iteration as an improvement.

## Demo data

The repository may include synthetic HR and procurement demonstration materials. These are fictional examples for testing and should not be treated as real company policies, supplier offers, or legal/financial advice.

If you choose to commit demo documents, make sure they contain no personal, confidential, or licensed material. The `.gitignore` intentionally excludes common private upload and generated-data directories, but does not blanket-ignore every PDF or CSV file.

## Troubleshooting

### Frontend cannot reach the backend
- Confirm FastAPI is running.
- Check `VITE_API_BASE_URL` in `frontend/.env`.
- Confirm the backend CORS configuration permits the exact frontend origin, such as `http://localhost:5173`.
- Inspect the backend terminal for exceptions. A server-side 500 response can sometimes appear in the browser as a CORS or fetch failure.

### Supabase reports `Bucket not found`
- Confirm the bucket is named exactly `forgeai-documents`.
- Confirm it exists in the same Supabase project configured in the backend.
- Confirm the backend is using the expected project URL and service-role key.

### Vector search fails
- Confirm pgvector is enabled.
- Confirm the stored embedding dimension matches the query embedding dimension (currently 384 in this setup).
- Confirm the vector search RPC exists and its parameter names/types match the backend call.
- Reload the PostgREST schema cache after changing RPC functions if required.

### Chat history does not appear after reload
- Confirm the conversation GET endpoint is registered.
- Confirm the frontend API client calls the correct endpoint and passes the selected agent and version IDs.
- Confirm chat messages are persisted by the backend, not only held in React state.
- Check the browser Network panel and backend logs for the first failing request.

## Security checklist before publishing

- [ ] `backend/secrets.json` is not tracked by Git.
- [ ] No `.env` file or API key is committed.
- [ ] Supabase service-role key is backend-only.
- [ ] Storage bucket is private.
- [ ] Project ownership is checked on every user-scoped database operation.
- [ ] No real user documents or personal data are included in demo assets.
- [ ] CORS allows only the origins required by the deployment.
- [ ] Debug mode and overly detailed error responses are disabled in production.

## Current status

This README documents the project architecture and setup decisions. It is not a claim that every assignment requirement or integration is fully implemented. Check the running application, API routes, and latest evaluation reports to determine which capabilities are currently complete.

## License

Add the license and ownership terms applicable to this repository before making it public.
