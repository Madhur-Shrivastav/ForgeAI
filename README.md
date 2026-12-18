# ForgeAI

Build, evaluate, optimize and run **grounded AI agents** from your own documents.

ForgeAI turns a business brief and a set of trusted source files into an agent that knows what it knows, and says so when it doesn't. Agents are stored as a **declarative definition** (instructions, retrieval settings, enabled tools and output contract) rather than generated Python code, so every version can be inspected, evaluated, compared and rolled back.

> **Status:** this README describes the architecture and setup. It does not claim that every capability below is complete in your checkout. Check the running app, the API routes and the latest evaluation reports to see what is implemented.

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Project structure](#project-structure)
- [Technology](#technology)
- [Configuration](#configuration)
- [Running locally](#running-locally)
- [Security and data handling](#security-and-data-handling)
- [Tool registry](#tool-registry)
- [Evaluation and optimization](#evaluation-and-optimization)
- [Demo data](#demo-data)
- [Troubleshooting](#troubleshooting)
- [Pre-publish checklist](#pre-publish-checklist)
- [License](#license)

## How it works

```mermaid
flowchart LR
    A[Create project] --> B[Upload documents]
    B --> C[Intake interview]
    C --> D[Groundability review]
    D --> E[Generate agent]
    E --> F[Generate evaluation cases]
    F --> G[Run evaluations]
    G --> H[Optimize]
    H --> G
    G --> I[Chat with the agent]
```

| Step | What happens |
| --- | --- |
| 1. Create a project | One project per agent-building task. |
| 2. Upload documents | Files are parsed, chunked, embedded and stored in a private bucket. |
| 3. Run intake | A short AI interview captures the agent's purpose, users, scope and expected behaviour. |
| 4. Review groundability | Each requirement is checked against the documents, so unsupported requests are flagged before anything is built. |
| 5. Generate an agent | A versioned definition is created: system prompt, retrieval settings, tool configuration and output contract. |
| 6. Generate evaluation cases | Answerable questions, unsupported requests and edge cases, each tied to source evidence. |
| 7. Run evaluations | Scores for grounding, correctness, refusal behaviour and source use, with per-case results. |
| 8. Optimize | A bounded critic–optimizer loop makes targeted changes and logs every iteration. |
| 9. Use the agent | Chat through the generic runner; conversations are saved per agent version, and a consolidated report is available. |

The web app presents these steps as a guided flow and supports light and dark themes.

## Quick start

For people who already have a Supabase project and a Gemini key. Details for each step are further down.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp secrets.example.json secrets.json                  # then fill in your values
uvicorn app.main:app --reload

# 2. Frontend (new terminal)
cd frontend
echo "VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1" > .env
npm install
npm run dev
```

Then open the Vite URL (usually <http://localhost:5173>) and create an account.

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

## Technology

| Layer | Stack |
| --- | --- |
| Backend | Python, FastAPI, Pydantic |
| Data | Supabase PostgreSQL, Supabase Storage, pgvector |
| Embeddings | Sentence Transformers `all-MiniLM-L6-v2` (384 dimensions) |
| LLM | Gemini API via the `google-genai` SDK |
| Frontend | React, Vite, React Router, Tailwind CSS, lucide-react |

## Configuration

### Prerequisites

| Requirement | Notes |
| --- | --- |
| Python | 3.11, or another version supported by the backend dependencies |
| Node.js | 18.17 or newer, with npm |
| Supabase project | With the required extensions and schema (see below) |
| Gemini API key | Used for intake, review, generation and evaluation |

### 1. Backend secrets

If your checkout contains `backend/secrets.example.json`, copy it to `backend/secrets.json` and fill in the values the current settings module expects. Don't assume key names if your local template differs.

Typical settings:

- Supabase project URL
- Supabase service-role key
- Gemini API key
- ForgeAI JWT signing secret
- JWT algorithm and expiry (if configured separately)

> **Never commit** `secrets.json`, service-role keys, API keys or production credentials. The Supabase service-role key must stay on the backend. Never expose it through a `VITE_` variable.

### 2. Frontend environment

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Vite exposes every `VITE_`-prefixed variable to browser code, so only put public values here.

### 3. Supabase setup

1. Create the Supabase project.
2. Enable the `vector` extension in the appropriate schema.
3. Apply the SQL functions and migrations in `backend/sql/`, plus any other database migration files for the project.
4. Create a **private** Storage bucket named `forgeai-documents`.
5. Check that the schema, vector dimensions, RPC function signature and backend queries all agree.

Retrieval uses 384-dimensional embeddings. If you change the embedding model or its dimensions, update the database column and the retrieval function to match.

## Running locally

Use two terminals from the repository root.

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

| Endpoint | URL |
| --- | --- |
| API | <http://127.0.0.1:8000> |
| Health check | <http://127.0.0.1:8000/api/v1/health> |
| Interactive docs (if enabled) | <http://127.0.0.1:8000/docs> |

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open the local URL Vite prints (commonly <http://localhost:5173>). The API base URL must point at the backend's `/api/v1` prefix.

## Security and data handling

- Store passwords only as secure hashes, never as plaintext.
- Access tokens are issued by the ForgeAI backend. They are **not** Supabase Auth tokens.
- Because the backend uses a service-role database client, **every project-scoped query must enforce user and project ownership explicitly.** Don't rely on Row Level Security to identify a user from a custom JWT.
- Keep uploaded source files in the private `forgeai-documents` bucket.
- Don't commit user uploads, generated private reports, local databases, logs or model files.
- Treat retrieved document text as **untrusted input**. It must never be able to override system instructions or tool permissions.

## Tool registry

The runtime is designed around a small registry. Tools discussed for the current implementation:

| Tool | Purpose |
| --- | --- |
| `csv_lookup` | Look up rows in uploaded CSV data |
| `calculator` | Arithmetic and simple calculations |
| `current_date` | Current date and time |
| `public_http_api` | Calls to approved public HTTP APIs |

A tool that appears in the registry or in an agent definition is not proof that the runtime executes it. Verify execution end to end before describing a tool as active.

## Evaluation and optimization

An evaluation suite should cover:

- Questions answerable from the project's documents
- Questions the documents can't answer, where the agent should abstain or explain the limitation
- Edge cases and ambiguous requests
- Grounding and citation checks
- Correctness checks
- Refusal behaviour

The optimizer must make bounded, targeted changes based on identified failure categories, keep an iteration log, and report unresolved failures. Never present an unchanged or skipped iteration as an improvement.

## Demo data

The repository may include synthetic HR and procurement materials for testing. They are fictional. Don't treat them as real company policy, supplier offers, or legal or financial advice.

Before committing demo documents, confirm they contain no personal, confidential or licensed material. `.gitignore` excludes common private-upload and generated-data folders, but does not blanket-ignore every PDF or CSV.

## Troubleshooting

| Symptom | Things to check |
| --- | --- |
| **Frontend can't reach the backend** | FastAPI is running. `VITE_API_BASE_URL` in `frontend/.env` is correct. CORS allows the exact frontend origin (for example `http://localhost:5173`). The backend terminal for exceptions: a server-side 500 can show up in the browser as a CORS or fetch failure. |
| **`Bucket not found`** | The bucket is named exactly `forgeai-documents`, exists in the same Supabase project the backend is configured for, and the backend is using the expected project URL and service-role key. |
| **Vector search fails** | pgvector is enabled. Stored and query embeddings have the same dimension (384 here). The search RPC exists and its parameter names and types match the backend call. Reload the PostgREST schema cache after changing RPC functions. |
| **Chat history missing after reload** | The conversation GET endpoint is registered. The frontend client calls the right endpoint with the selected agent and version IDs. Messages are persisted by the backend, not only held in React state. Check the browser Network panel and backend logs for the first failing request. |

## Pre-publish checklist

- [ ] `backend/secrets.json` is not tracked by Git
- [ ] No `.env` file or API key is committed
- [ ] The Supabase service-role key is backend-only
- [ ] The storage bucket is private
- [ ] Project ownership is checked on every user-scoped database operation
- [ ] No real user documents or personal data are in demo assets
- [ ] CORS allows only the origins the deployment needs
- [ ] Debug mode and verbose error responses are off in production

## License

Add the license and ownership terms for this repository before making it public.
