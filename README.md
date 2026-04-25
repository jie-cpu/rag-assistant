# 🚀 Hybrid RAG + Kubernetes Project

## 📌 Project Overview

This project is a **Hybrid Retrieval System** that combines:

- 🔍 Semantic Search (no LLM)
- 🤖 RAG (Retrieval-Augmented Generation with LLM)
- ☁️ Cloud-native deployment using Kubernetes
- 📦 Containerization with Docker
- ☁️ Deployment on Google Cloud Platform / AWS

---

## 🎯 Goals

- Demonstrate **Kubernetes (K8s)** skills
- Show **cloud deployment experience**
- Build a **real-world AI system**
- Combine **ML + Backend + DevOps**

---

## 🧠 System Modes

### 1️⃣ Semantic Search Mode (No LLM)

- Input: user query
- Process:
  - Convert query → embedding
  - Search in vector database
- Output:
  - Top-K relevant document chunks

👉 No generation, only retrieval

---

### 2️⃣ RAG Mode (With LLM)

- Input: user query
- Process:
  - Retrieve relevant chunks
  - Send chunks + query to LLM
- Output:
  - Generated answer

👉 Combines retrieval + generation

---

## 🏗️ Tech Stack

- **Backend**: FastAPI + LlamaIndex
- **Frontend**: Next.js 14 + Tailwind CSS
- **Embedding Model**: `BAAI/bge-small-en-v1.5` (HuggingFace)
- **LLM Providers**: Google Gemini, Claude/Anthropic
- **Orchestration**: Kubernetes (K8s)
- **Containerization**: Docker
- **Cloud Platform**: GCP / AWS

## 🧱 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Kubernetes Cluster                      │
│                                                              │
│  ┌──────────────┐         ┌──────────────┐                 │
│  │   Frontend   │────────▶│   Backend    │                 │
│  │  (Next.js)   │         │  (FastAPI)   │                 │
│  └──────────────┘         └──────────────┘                 │
│                                   │                         │
│                                   ▼                         │
│                          ┌──────────────┐                   │
│                          │   Weaviate   │                   │
│                          │ Vector Store │                   │
│                          └──────────────┘                   │
│                                   │                         │
│                    ┌──────────────┴──────────────┐         │
│                    ▼                             ▼         │
│           ┌──────────────┐              ┌──────────────┐   │
│           │  Embedding   │              │     LLM      │   │
│           │    Model     │              │  (Optional)  │   │
│           └──────────────┘              └──────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### Architecture Components

- **Frontend**: Next.js 14 + Tailwind CSS (User Interface)
- **Backend**: FastAPI + LlamaIndex (API Server)
- **Vector Store**: Weaviate (Persistent vector database for Kubernetes)
- **Embedding Model**: BAAI/bge-small-en-v1.5 (HuggingFace)
- **LLM**: Google Gemini / Claude (Optional, for RAG mode)
- **Orchestration**: Kubernetes (Deployment, Service, ConfigMap)
- **Container Runtime**: Docker

---

## 📁 Project Structure

```text
rag-k8s/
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
├── k8s/                         # Kubernetes manifests
│   ├── backend-deployment.yaml  # Backend deployment
│   ├── backend-service.yaml     # Backend service
│   ├── frontend-deployment.yaml # Frontend deployment
│   ├── frontend-service.yaml    # Frontend service
│   ├── weaviate-deployment.yaml # Weaviate vector database
│   ├── weaviate-service.yaml    # Weaviate service
│   ├── configmap.yaml           # Configuration
│   └── secret.yaml              # API secrets
│
├── docker-compose.yml           # Local development
└── README.md
```

---

## ✨ Features

- 📤 Upload documents (PDF, TXT, DOCX, MD)
- 🔍 Build vector search index from uploaded files
- ❓ Ask natural language questions against your documents
- 🔀 **Dual Mode Operation**:
  - 🔍 **Semantic Search Mode**: Fast retrieval without LLM
  - 🤖 **RAG Mode**: Enhanced answers with LLM generation
- 💬 Get answers with source citations and similarity scores
- 🔄 Switch between LLM models at query time
- 🎯 Responsive UI with real-time progress tracking
- ☸️ Kubernetes-ready deployment manifests

---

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

## ☸️ Kubernetes Deployment

### Prerequisites
- Kubernetes cluster (GKE, EKS, or local minikube/kind)
- kubectl configured to communicate with your cluster
- Docker installed for building images
- Container registry (GCR, ECR, or Docker Hub)

### Build and Push Docker Images

#### For GCP (Google Container Registry)
```bash
# Build and push backend
docker build -t gcr.io/PROJECT_ID/rag-backend:latest backend/
gcloud auth configure-docker
docker push gcr.io/PROJECT_ID/rag-backend:latest

# Build and push frontend
docker build -t gcr.io/PROJECT_ID/rag-frontend:latest frontend/
docker push gcr.io/PROJECT_ID/rag-frontend:latest
```

#### For AWS (Elastic Container Registry)
```bash
# Login to ECR
aws ecr get-login-password --region REGION | docker login --username AWS --password-stdin ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com

# Build and push backend
docker build -t ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/rag-backend:latest backend/
docker push ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/rag-backend:latest

# Build and push frontend
docker build -t ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/rag-frontend:latest frontend/
docker push ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/rag-frontend:latest
```

### Deploy to Kubernetes

```bash
# Create namespace
kubectl create namespace rag-k8s

# Deploy ConfigMap
kubectl apply -f k8s/configmap.yaml -n rag-k8s

# Deploy Weaviate vector database
kubectl apply -f k8s/weaviate-deployment.yaml -n rag-k8s
kubectl apply -f k8s/weaviate-service.yaml -n rag-k8s

# Deploy backend
kubectl apply -f k8s/backend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/backend-service.yaml -n rag-k8s

# Deploy frontend
kubectl apply -f k8s/frontend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/frontend-service.yaml -n rag-k8s
```

### Access the Application

```bash
# Get frontend service URL
kubectl get svc rag-frontend -n rag-k8s

# If using LoadBalancer, access via external IP
# If using NodePort, access via <NodeIP>:<NodePort>
# If using minikube, use: minikube service rag-frontend -n rag-k8s
```

### Scale the Application

```bash
# Scale backend
kubectl scale deployment rag-backend --replicas=3 -n rag-k8s

# Scale frontend
kubectl scale deployment rag-frontend --replicas=2 -n rag-k8s
```

### View Logs

```bash
# Backend logs
kubectl logs -f deployment/rag-backend -n rag-k8s

# Frontend logs
kubectl logs -f deployment/rag-frontend -n rag-k8s
```

---

## 🌐 Cloud Deployment (GCP Cloud Run) - Legacy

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

### Query Parameters

The `/api/query` endpoint accepts the following parameters:

```json
{
  "question": "What is this document about?",
  "mode": "rag",           // "rag" or "semantic_search"
  "llm_provider": "gemini" // "gemini", "anthropic", or null (for semantic_search)
}
```

- **mode**: `"rag"` (default) - Uses LLM to generate answers
- **mode**: `"semantic_search"` - Returns only relevant document chunks without LLM generation
- **llm_provider**: Required when mode is `"rag"`, ignored when mode is `"semantic_search"`

### Query Examples

#### RAG Mode (with LLM)
```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is this document about?",
    "mode": "rag",
    "llm_provider": "gemini"
  }'
```

#### Semantic Search Mode (no LLM)
```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is this document about?",
    "mode": "semantic_search"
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

- **API Keys**: Stored in Kubernetes Secrets or cloud secret managers
- **CORS**: Backend currently allows all origins; frontend uses same-origin `/api/*` proxy in production
- **Unauthenticated**: Currently allows public access
- **Rate Limiting**: Recommended to add for production
- **Network Policies**: Configure Kubernetes Network Policies for cluster security

## 🐛 Troubleshooting

### Kubernetes Deployment Issues

#### Pods not starting
```bash
# Check pod status
kubectl get pods -n rag-k8s

# Check pod logs
kubectl logs <pod-name> -n rag-k8s

# Describe pod for events
kubectl describe pod <pod-name> -n rag-k8s
```

#### Service not accessible
```bash
# Check service endpoints
kubectl get endpoints -n rag-k8s

# Check service configuration
kubectl describe svc <service-name> -n rag-k8s

# Test connectivity from within cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- curl http://rag-backend:8080/api/health
```

#### Image pull errors
- Ensure images are pushed to the correct registry
- Check image pull secrets if using private registry
- Verify image tags match deployment configuration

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
