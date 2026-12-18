# ForgeAI Backend

## Implemented

- FastAPI application and health endpoint
- Custom registration/login with Argon2id password hashing
- ForgeAI JWT authentication
- Project create/list/read/update/delete
- Local PDF, CSV, DOCX, TXT and Markdown uploads
- Text extraction, normalization and overlapping chunking
- 384-dimensional `all-MiniLM-L6-v2` embeddings
- Supabase document metadata and pgvector chunk storage
- Project-scoped semantic search through a service-role-only SQL function

## Configure Supabase

1. Apply the corrected full ForgeAI migration in the Supabase SQL Editor.
2. Apply `sql/001_service_vector_search.sql` in the Supabase SQL Editor.
3. Copy `secrets.example.json` to `secrets.json` and add your project URL and service-role key.
4. Replace `jwt_secret_key` with a random secret of at least 32 characters.

The service-role key must remain backend-only. ForgeAI-issued JWTs are not
Supabase Auth JWTs. The API verifies each token and checks project ownership
before every user-owned database operation. The vector-search SQL function
also receives and checks the authenticated owner's ID.

## Install (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The first document upload or search downloads/loads the SentenceTransformers
model and may take a few minutes. Original documents are stored under
`backend/storage/projects/`.

## API routes

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| GET | `/api/v1/auth/me` | Current user |
| POST | `/api/v1/projects` | Create project |
| GET | `/api/v1/projects` | List projects |
| GET | `/api/v1/projects/{project_id}` | Get project |
| PATCH | `/api/v1/projects/{project_id}` | Update project |
| DELETE | `/api/v1/projects/{project_id}` | Delete project |
| POST | `/api/v1/projects/{project_id}/documents` | Upload document |
| GET | `/api/v1/projects/{project_id}/documents` | List documents |
| DELETE | `/api/v1/projects/{project_id}/documents/{document_id}` | Delete document |
| POST | `/api/v1/projects/{project_id}/search` | Semantic search |
| GET | `/api/v1/health` | Health check |

All endpoints except registration, login and health require a ForgeAI Bearer
token.

## Current limitations

- Upload size is capped at 25 MB.
- `.doc` and Excel files are not yet supported by the extractor.
- Ingestion currently runs synchronously in the API request; background jobs
  and retry handling are future work.
- Add rate limiting, email verification, password reset, refresh-token
  rotation, malware scanning and audit logging before production.
