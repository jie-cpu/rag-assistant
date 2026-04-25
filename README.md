# RAG Document Q&A

A production-style RAG (Retrieval-Augmented Generation) application for intelligent document question-answering.

- **Backend**: FastAPI + LlamaIndex
- **Frontend**: Next.js 14 + Tailwind CSS
- **Embedding Model**: `BAAI/bge-small-en-v1.5` (HuggingFace)
- **LLM Providers**: Google Gemini (currently), Claude/Anthropic (optional)

## 🚀 Live Demo
- **Frontend**: https://rag-frontend-z3ojs3azpa-ey.a.run.app
- **Backend API**: https://rag-backend-z3ojs3azpa-ey.a.run.app
- **Health Check**: https://rag-backend-z3ojs3azpa-ey.a.run.app/api/health

## 📍 Deployment Location
- **Cloud Platform**: Google Cloud Platform (GCP)
- **Service**: Cloud Run
- **Project ID**: `rag-jackpeng-20260420`
- **Region**: `europe-west3`
- **Frontend Service**: `rag-frontend`
- **Backend Service**: `rag-backend`

Production endpoints:
- Frontend: https://rag-frontend-z3ojs3azpa-ey.a.run.app
- Backend: https://rag-backend-z3ojs3azpa-ey.a.run.app

## ✨ Features
- 📤 Upload documents (PDF, TXT, DOCX, MD)
- 🔍 Build vector search index from uploaded files
- ❓ Ask natural language questions against your documents
- 💬 Get answers with source citations and similarity scores
- 🔄 Switch between LLM models at query time
- 🎯 Responsive UI with real-time progress tracking

## 📁 Project Structure
```text
RAG/
├── backend/                     # FastAPI service
│   ├── app/
│   │   ├── api/endpoints/       # upload, build, query endpoints
│   │   ├── services/            # RAG logic, file service
│   │   ├── models/              # Pydantic schemas
│   │   ├── utils/               # PDF processing utilities
│   │   ├── config.py            # Configuration management
│   │   └── main.py              # FastAPI app initialization
│   ├── Dockerfile               # Multi-stage Python image
│   ├── requirements.txt
│   └── run.py                   # Uvicorn entrypoint
│
├── frontend/                    # Next.js UI
│   ├── src/app/page.tsx         # Main UI component
│   ├── Dockerfile               # Node.js alpine image
│   ├── next.config.js
│   ├── tailwind.config.js
│   └── package.json
│
├── cloudbuild.yaml              # GCP Cloud Build configuration
├── docker-compose.yml           # Local development
└── README.md
```

## 🛠️ Local Development

### Prerequisites
- Docker & Docker Compose (recommended)
- Or: Python 3.11+, Node.js 20+, npm

### Run with Docker Compose
```bash
docker compose up -d --build
```

Access locally:
- **Frontend**: http://localhost:3000
- **Backend**: http://localhost:8000
- **API Health**: http://localhost:8000/api/health

### Environment Variables (Local)
Create `.env` in repo root:
```env
GEMINI_API_KEY=your_gemini_api_key_here
# Optional:
ANTHROPIC_API_KEY=your_anthropic_key_here
DEBUG=False
PORT=8080
```

## 🌐 Cloud Deployment (GCP Cloud Run)

### Prerequisites
- GCP Project with Cloud Run enabled
- Gemini API key stored in GCP Secret Manager
- gcloud CLI installed and authenticated

### Deploy Backend
```bash
gcloud run deploy rag-backend \
  --source backend \
  --region europe-west3 \
  --allow-unauthenticated \
  --cpu 4 \
  --memory 8Gi \
  --concurrency 1 \
  --timeout 900 \
  --port 8080 \
  --set-env-vars DEBUG=False \
  --set-secrets GEMINI_API_KEY=gemini-api-key:latest
```

### Deploy Frontend
```bash
gcloud run deploy rag-frontend \
  --source frontend \
  --region europe-west3 \
  --allow-unauthenticated \
  --cpu 1 \
  --memory 1Gi \
  --concurrency 5 \
  --timeout 300 \
  --port 3000
```

### Frontend-Backend Routing (Production)
- Frontend calls same-origin APIs (`/api/*`) from browser code.
- `frontend/next.config.js` rewrites `/api/:path*` to backend HTTPS:
  - `https://rag-backend-z3ojs3azpa-ey.a.run.app/api/:path*`
- This avoids browser CORS and mixed-content issues.

### Automatic Deployment with Cloud Build
Every push to `main` branch triggers automatic deployment:

```bash
git add .
git commit -m "Your changes"
git push origin main
```

Configuration is in `cloudbuild.yaml` — see Cloud Build triggers at:
https://console.cloud.google.com/cloud-build/triggers?project=rag-jackpeng-20260420

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/files/upload` | Upload document (multipart/form-data) |
| `GET` | `/api/files` | List uploaded files |
| `DELETE` | `/api/files/{filename}` | Delete file |
| `POST` | `/api/build` | Build RAG index from files |
| `GET` | `/api/build/status` | Check build progress |
| `POST` | `/api/query` | Ask question to RAG system |
| `GET` | `/api/health` | Health check + RAG readiness |

### Query Example
```bash
curl -X POST https://rag-frontend-z3ojs3azpa-ey.a.run.app/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is this document about?",
    "llm_provider": "gemini"
  }'
```

## ⚙️ Configuration

### Backend Config (`backend/app/config.py`)
- `EMBEDDING_MODEL`: HuggingFace model for embeddings (default: `BAAI/bge-small-en-v1.5`)
- `CHUNK_SIZE`: Document chunk size for embedding (default: 1024)
- `CHUNK_OVERLAP`: Overlap between chunks (default: 50)
- `SIMILARITY_TOP_K`: Number of sources to retrieve (default: 3)
- `PORT`: Server port (default: 8080, auto-set by Cloud Run)

### CORS Configuration (`backend/app/main.py`)
Current settings:
- `allow_origins=["*"]`
- `allow_methods=["*"]`
- `allow_headers=["*"]`
- `allow_credentials=False`

Note: In production, browser traffic is routed through frontend same-origin `/api/*` rewrite, so backend CORS is not relied on for normal web usage.

## 🔐 Security

- **API Keys**: Stored in GCP Secret Manager (not in code)
- **CORS**: Backend currently allows all origins; frontend uses same-origin `/api/*` proxy in production
- **Unauthenticated**: Currently allows public access
- **Rate Limiting**: Recommended to add for production

## 🐛 Troubleshooting

### Backend won't start on Cloud Run
- Check CPU quota: `gcloud compute project-info describe --project=PROJECT_ID`
- Increase timeout if embedding model is slow (default: 900s)
- Check logs: `gcloud run services logs read rag-backend --region=europe-west3`

### Frontend can't reach backend
- Verify frontend rewrite in `frontend/next.config.js` is present and deployed
- Test same-origin API path directly:
  - `curl -s https://rag-frontend-z3ojs3azpa-ey.a.run.app/api/health`
- Ensure backend service is healthy:
  - `curl -s https://rag-backend-z3ojs3azpa-ey.a.run.app/api/health`

### Mixed Content errors in browser console
- If error stack includes extension scripts such as `contentFlatScript.bundle.js` or `linnk-sidebar-flat`, this is browser extension-injected traffic, not app bundle traffic.
- Validate with Incognito mode (extensions disabled by default) or disable the extension and retest.

### Build index takes too long
- Reduce document size or use fewer files
- Increase backend CPU/memory allocation
- Consider preprocessing documents before upload

## 📝 License
MIT

## 👤 Author
[Your Name/Company]
