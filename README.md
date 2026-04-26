# 🚀 Enterprise RAG System - Kubernetes + AWS

## 📌 Project Overview

A production-ready **Retrieval-Augmented Generation (RAG)** system with cloud-native deployment capabilities. Combines semantic search, LLM-powered generation, and enterprise-grade infrastructure.

### 🎯 Key Highlights

- **🏗️ Clean Architecture**: Modular design with separation of concerns
- **☁️ Cloud-Native**: Kubernetes manifests for production deployment
- **🔍 Hybrid Search**: Semantic search + RAG with multiple LLM providers
- **💾 Scalable Storage**: PostgreSQL + pgvector for vector embeddings
- **🎨 Modern UI**: ChatGPT-style interface with session management
- **🔧 Production-Ready**: Health checks, resource limits, persistent storage
- **🔒 Security**: Secret management ready for AWS Secrets Manager

---

## 🏗️ Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.11)
- **RAG Engine**: LlamaIndex
- **Vector Database**: PostgreSQL 16 + pgvector extension
- **Embedding Model**: BAAI/bge-small-en-v1.5 (HuggingFace)
- **LLM Providers**: 
  - DeepSeek (OpenAI-compatible API)
  - Google Gemini (v1 SDK)
  - Anthropic Claude (optional)

### Frontend
- **Framework**: Next.js 14 (App Router)
- **Styling**: Tailwind CSS
- **Icons**: Lucide React
- **State Management**: React Hooks

### Infrastructure
- **Orchestration**: Kubernetes (EKS-ready)
- **Containerization**: Docker
- **Cloud Platform**: AWS (EKS, ECR, Secrets Manager)
- **Database**: Amazon RDS for PostgreSQL (recommended)
- **Load Balancer**: AWS ALB (recommended)

## 🧱 System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Kubernetes Cluster (EKS)                 │
│                                                              │
│  ┌──────────────┐         ┌──────────────┐                 │
│  │   Frontend   │────────▶│   Backend    │                 │
│  │  (Next.js)   │         │  (FastAPI)   │                 │
│  │  2 replicas  │         │  2 replicas  │                 │
│  └──────────────┘         └──────────────┘                 │
│                                   │                         │
│                                   ▼                         │
│                          ┌──────────────┐                   │
│                          │  PostgreSQL  │                   │
│                          │  + pgvector  │                   │
│                          │  (RDS/Aurora)│                   │
│                          └──────────────┘                   │
│                                   │                         │
│                    ┌──────────────┴──────────────┐         │
│                    ▼                             ▼         │
│           ┌──────────────┐              ┌──────────────┐   │
│           │  Embedding   │              │     LLM      │   │
│           │    Model     │              │  (Optional)  │   │
│           │  (Local)     │              │  DeepSeek/   │   │
│           └──────────────┘              │   Gemini     │   │
│                                         └──────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │ AWS Secrets     │
                    │ Manager         │
                    │ (API Keys)      │
                    └──────────────────┘
```

### Architecture Components

- **Frontend**: Next.js 14 with App Router, React state management, responsive design
- **Backend**: FastAPI with async support, Pydantic validation, clean service layer
- **Vector Database**: PostgreSQL 16 with pgvector extension for similarity search
- **Embedding Model**: BAAI/bge-small-en-v1.5 (384 dimensions, optimized for semantic search)
- **LLM Integration**: Direct API calls to DeepSeek and Gemini (no wrapper dependencies)
- **Orchestration**: Kubernetes with Deployments, Services, ConfigMaps, Secrets, PVCs
- **Storage**: Persistent volumes for uploaded files and embeddings cache
- **Secret Management**: AWS Secrets Manager integration ready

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
│   ├── namespace.yaml           # Namespace definition
│   ├── postgres-deployment.yaml # PostgreSQL + pgvector
│   ├── postgres-service.yaml    # PostgreSQL service
│   ├── postgres-pvc.yaml        # PostgreSQL storage
│   ├── backend-deployment.yaml  # Backend deployment
│   ├── backend-service.yaml     # Backend service
│   ├── backend-pvcs.yaml        # Backend storage (files, cache)
│   ├── frontend-deployment.yaml # Frontend deployment
│   ├── frontend-service.yaml    # Frontend service
│   ├── configmap.yaml           # Configuration
│   └── secret.example.yaml      # Secret template (DO NOT commit real keys)
│
├── docker-compose.yml           # Local development
└── README.md
```

---

## ✨ Features

### Core Functionality
- 📤 **Multi-format Upload**: PDF, TXT, DOCX, MD support with PDF text extraction
- 🔍 **Vector Index Building**: Efficient chunking (512 tokens) with overlap (20 tokens)
- ❓ **Natural Language Queries**: Ask questions against your documents
- 🔀 **Dual Mode Operation**:
  - 🔍 **Semantic Search Mode**: Fast retrieval without LLM (pure vector similarity)
  - 🤖 **RAG Mode**: Enhanced answers with LLM generation (context-aware)
- 💬 **Source Citations**: Relevant document chunks with similarity scores and page numbers
- 🔄 **Multi-LLM Support**: Switch between DeepSeek and Gemini at query time
- 🎯 **Real-time Progress**: Build progress tracking with percentage and status updates

### UI/UX Features
- 💬 **ChatGPT-style Interface**: Modern, intuitive chat experience
- 📱 **Fully Responsive**: Optimized for desktop, tablet, and mobile
- 🗂️ **Session Management**: Create, rename, switch, and delete chat sessions
- 🔍 **Query Highlighting**: User's question terms highlighted in source content
- 📄 **Source Deduplication**: Group sources by file with aggregated page numbers
- 🎨 **Light Minimalist Design**: Clean, professional visual style
- 📊 **Collapsible Source List**: Expandable source citations within message bubbles

### Infrastructure Features
- ☸️ **Kubernetes-Ready**: Production manifests with health checks and resource limits
- 💾 **Persistent Storage**: PVCs for PostgreSQL, uploaded files, and embeddings cache
- 🔒 **Secret Management**: Ready for AWS Secrets Manager integration
- 🚀 **Horizontal Scaling**: Configurable replica counts for high availability
- 🏥 **Health Checks**: Liveness and readiness probes for all services
- 📊 **Resource Management**: CPU and memory requests/limits defined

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
DEEPSEEK_API_KEY=your_deepseek_api_key_here
# Optional:
ANTHROPIC_API_KEY=your_anthropic_key_here
DEBUG=False
PORT=8000
```

---

## ☸️ AWS EKS Deployment

### Prerequisites
- AWS CLI configured with appropriate permissions
- kubectl installed
- eksctl installed (recommended for EKS cluster creation)
- Docker installed for building images
- AWS ECR repository created

### Step 1: Create EKS Cluster

Using eksctl (recommended):
```bash
# Create cluster with node group
eksctl create cluster \
  --name rag-k8s \
  --region us-east-1 \
  --node-type t3.medium \
  --nodes 2 \
  --nodes-min 2 \
  --nodes-max 4 \
  --managed
```

Or using AWS Console/CloudFormation.

### Step 2: Configure kubectl

```bash
# Update kubeconfig
aws eks update-kubeconfig --region us-east-1 --name rag-k8s

# Verify connection
kubectl get nodes
```

### Step 3: Create ECR Repositories

```bash
# Create backend repository
aws ecr create-repository --repository-name rag-backend --region us-east-1

# Create frontend repository
aws ecr create-repository --repository-name rag-frontend --region us-east-1
```

### Step 4: Build and Push Docker Images

```bash
# Login to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com

# Build and push backend
docker build -t <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/rag-backend:latest backend/
docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/rag-backend:latest

# Build and push frontend
docker build -t <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/rag-frontend:latest frontend/
docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/rag-frontend:latest
```

### Step 5: Update K8s Manifests

Update image references in deployment files:
- `k8s/backend-deployment.yaml`: Replace `gcr.io/PROJECT_ID/rag-backend:latest` with your ECR URL
- `k8s/frontend-deployment.yaml`: Replace `gcr.io/PROJECT_ID/rag-frontend:latest` with your ECR URL

### Step 6: Create Secrets from AWS Secrets Manager

```bash
# Store API keys in AWS Secrets Manager
aws secretsmanager create-secret \
  --name rag-k8s/gemini-api-key \
  --secret-string "your_gemini_api_key" \
  --region us-east-1

aws secretsmanager create-secret \
  --name rag-k8s/deepseek-api-key \
  --secret-string "your_deepseek_api_key" \
  --region us-east-1

aws secretsmanager create-secret \
  --name rag-k8s/postgres-password \
  --secret-string "your_secure_password" \
  --region us-east-1
```

Then create Kubernetes secret (or use External Secrets Operator):
```bash
kubectl create secret generic rag-secrets \
  --from-literal=gemini-api-key=$(aws secretsmanager get-secret-value --secret-id rag-k8s/gemini-api-key --query SecretString --output text --region us-east-1) \
  --from-literal=deepseek-api-key=$(aws secretsmanager get-secret-value --secret-id rag-k8s/deepseek-api-key --query SecretString --output text --region us-east-1) \
  --from-literal=postgres-user=raguser \
  --from-literal=postgres-password=$(aws secretsmanager get-secret-value --secret-id rag-k8s/postgres-password --query SecretString --output text --region us-east-1) \
  -n rag-k8s
```

### Step 7: Deploy to Kubernetes

```bash
# Apply namespace
kubectl apply -f k8s/namespace.yaml

# Apply ConfigMap
kubectl apply -f k8s/configmap.yaml -n rag-k8s

# Deploy PostgreSQL
kubectl apply -f k8s/postgres-pvc.yaml -n rag-k8s
kubectl apply -f k8s/postgres-deployment.yaml -n rag-k8s
kubectl apply -f k8s/postgres-service.yaml -n rag-k8s

# Wait for PostgreSQL to be ready
kubectl wait --for=condition=ready pod -l app=postgres -n rag-k8s --timeout=300s

# Deploy backend
kubectl apply -f k8s/backend-pvcs.yaml -n rag-k8s
kubectl apply -f k8s/backend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/backend-service.yaml -n rag-k8s

# Deploy frontend
kubectl apply -f k8s/frontend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/frontend-service.yaml -n rag-k8s
```

### Step 8: Configure Load Balancer (Optional)

For production, use AWS ALB Ingress Controller:

```bash
# Install AWS Load Balancer Controller
kubectl apply -k "github.com/aws/eks-charts/stable/aws-load-balancer-controller?ref=master"

# Create Ingress (create k8s/ingress.yaml)
kubectl apply -f k8s/ingress.yaml
```

### Step 9: Access the Application

```bash
# Get frontend service URL
kubectl get svc rag-frontend -n rag-k8s

# If using LoadBalancer, access via external DNS
# If using NodePort, access via <NodeIP>:<NodePort>
```

### Step 10: Use Amazon RDS for PostgreSQL (Production Recommended)

For production, replace the PostgreSQL deployment with Amazon RDS:

```bash
# Create RDS PostgreSQL instance with pgvector
aws rds create-db-instance \
  --db-instance-identifier rag-postgres \
  --db-instance-class db.t3.medium \
  --engine postgres \
  --engine-version 16.1 \
  --master-username raguser \
  --master-user-password your_password \
  --allocated-storage 20 \
  --region us-east-1

# Install pgvector extension after instance is ready
# Connect to RDS and run: CREATE EXTENSION vector;
```

Then update `k8s/configmap.yaml` to use RDS endpoint instead of `postgres` service.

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
- `CHUNK_SIZE`: Document chunk size for embedding (default: 512 tokens)
- `CHUNK_OVERLAP`: Overlap between chunks (default: 20 tokens)
- `SIMILARITY_TOP_K`: Number of sources to retrieve (default: 5)
- `PORT`: Server port (default: 8000)
- `USE_POSTGRES`: Use PostgreSQL vector store (default: True)
- `POSTGRES_HOST`: PostgreSQL host (default: postgres)
- `POSTGRES_PORT`: PostgreSQL port (default: 5432)

### Frontend Config
- `NEXT_PUBLIC_API_URL`: Backend API URL (configured via environment variable)
- Responsive breakpoints: mobile (<768px), tablet (768-1024px), desktop (>1024px)

### Kubernetes ConfigMap
- `k8s/configmap.yaml`: Centralized configuration for all deployments
- Environment-specific overrides supported via multiple ConfigMaps

---

## 🔐 Security

### API Key Management
- **Development**: Environment variables in `.env` file (gitignored)
- **Production**: AWS Secrets Manager integration
- **Kubernetes**: Secrets with optional External Secrets Operator

### Recommended Security Enhancements
- **Authentication**: Add JWT or OAuth2 for user authentication
- **Rate Limiting**: Implement rate limiting per user/IP
- **Network Policies**: Configure Kubernetes Network Policies
- **TLS/SSL**: Enable HTTPS with cert-manager or AWS ACM
- **Input Validation**: Already implemented via Pydantic schemas
- **CORS**: Currently allows all origins; restrict in production
- **Secret Rotation**: Implement automatic secret rotation

### Current Security Posture
- ✅ Pydantic validation for all API inputs
- ✅ SQL injection prevention (ORM-based queries)
- ✅ No hardcoded secrets in code
- ⚠️ No authentication (public access)
- ⚠️ No rate limiting
- ⚠️ CORS allows all origins

---

## 🚀 Performance Optimization

### Backend Optimizations
- **Async I/O**: FastAPI with async/await for concurrent requests
- **Connection Pooling**: SQLAlchemy connection pooling for PostgreSQL
- **Caching**: Embeddings cache to avoid recomputation
- **Efficient Chunking**: Optimized chunk size (512) and overlap (20) for balance
- **Vector Index**: pgvector IVFFlat index for fast similarity search

### Frontend Optimizations
- **Code Splitting**: Next.js automatic code splitting
- **Image Optimization**: Next.js Image component
- **Lazy Loading**: Components loaded on demand
- **Memoization**: React hooks for expensive computations
- **Debouncing**: Input debouncing for search queries

### Infrastructure Optimizations
- **Horizontal Pod Autoscaler**: Scale based on CPU/memory
- **Resource Limits**: Prevent resource starvation
- **Liveness/Readiness Probes**: Ensure only healthy pods receive traffic
- **Persistent Volumes**: Separate storage for scalability

---

## 📊 Monitoring & Observability

### Recommended Additions
- **Metrics**: Prometheus + Grafana for system metrics
- **Logging**: ELK Stack or CloudWatch Logs
- **Tracing**: OpenTelemetry for distributed tracing
- **Alerting**: PagerDuty or CloudWatch Alarms

### Current Monitoring
- ✅ Health check endpoint (`/api/health`)
- ✅ Build progress tracking
- ✅ Kubernetes pod status
- ⚠️ No application metrics
- ⚠️ No distributed tracing
- ⚠️ No error tracking (Sentry recommended)

---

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

#### PostgreSQL connection issues
```bash
# Check PostgreSQL pod status
kubectl get pods -l app=postgres -n rag-k8s

# Check PostgreSQL logs
kubectl logs -l app=postgres -n rag-k8s

# Test connection from backend pod
kubectl exec -it deployment/rag-backend -n rag-k8s -- psql -h postgres -U raguser -d ragdb
```

#### Service not accessible
```bash
# Check service endpoints
kubectl get endpoints -n rag-k8s

# Check service configuration
kubectl describe svc <service-name> -n rag-k8s

# Test connectivity from within cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- curl http://rag-backend:8000/api/health
```

#### Image pull errors
- Ensure images are pushed to the correct registry
- Check image pull secrets if using private registry
- Verify image tags match deployment configuration
- For ECR: Verify AWS credentials are valid

### Backend Issues

#### Build index takes too long
- Reduce document size or use fewer files
- Increase backend CPU/memory allocation
- Consider preprocessing documents before upload
- Check if pgvector index is created properly

#### LLM API errors
- Verify API keys are correctly set in secrets
- Check API key quotas and limits
- Verify network connectivity to LLM providers
- Check LLM provider status pages for outages

### Frontend Issues

#### Cannot connect to backend
- Verify backend service is healthy: `kubectl get svc rag-backend -n rag-k8s`
- Check frontend environment variable for API URL
- Verify network policies allow pod-to-pod communication
- Check browser console for CORS errors

#### Mixed Content errors
- Ensure HTTPS is enabled in production
- Check if browser extensions are interfering
- Test in Incognito mode to rule out extensions

---

## 📚 Additional Resources

### Documentation
- [LlamaIndex Documentation](https://docs.llamaindex.ai/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Next.js Documentation](https://nextjs.org/docs)
- [pgvector Documentation](https://github.com/pgvector/pgvector)

### AWS Services
- [EKS Documentation](https://docs.aws.amazon.com/eks/)
- [ECR Documentation](https://docs.aws.amazon.com/AmazonECR/)
- [Secrets Manager Documentation](https://docs.aws.amazon.com/secretsmanager/)
- [RDS Documentation](https://docs.aws.amazon.com/rds/)

### Best Practices
- [Kubernetes Best Practices](https://kubernetes.io/docs/concepts/configuration/overview/)
- [FastAPI Performance](https://fastapi.tiangolo.com/performance/)
- [React Performance Optimization](https://react.dev/learn/render-and-commit)

---

## 📝 License

MIT

---

## 👤 Author

Built with ❤️ for demonstrating enterprise-grade RAG system architecture and cloud-native deployment skills.
