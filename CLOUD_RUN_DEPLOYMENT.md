# Cloud Run Deployment Guide

This guide deploys the RAG Assistant to Google Cloud Run for minimal cost.

## Architecture

```
Cloud Run (Backend) ← Cloud SQL (PostgreSQL + pgvector)
Cloud Run (Frontend) or Cloud Storage + CDN
```

## Prerequisites

- Google Cloud Project with billing enabled
- `gcloud` CLI installed: https://cloud.google.com/sdk/docs/install
- Docker installed
- GCP project ID (e.g., `my-project-123`)

```bash
# Set your project ID
export PROJECT_ID=your-project-id
export GCP_REGION=us-central1  # Change if needed

# Authenticate
gcloud auth login
gcloud config set project $PROJECT_ID
```

---

## Step 1: Create Cloud SQL Instance (PostgreSQL + pgvector)

```bash
# Enable APIs
gcloud services enable sqladmin.googleapis.com

# Create PostgreSQL instance
gcloud sql instances create rag-db \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region=$GCP_REGION \
  --backup

# Wait for instance to be ready
gcloud sql operations wait OPERATION_ID  # Replace with output from above

# Create database
gcloud sql databases create ragdb --instance=rag-db

# Create user
gcloud sql users create raguser --instance=rag-db --password

# Enable pgvector extension
gcloud sql connect rag-db --user=postgres <<EOF
CREATE EXTENSION IF NOT EXISTS vector;
\q
EOF
```

**Alternative (one-liner):**
```bash
gcloud sql instances create rag-db \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region=$GCP_REGION \
  --database-flags=cloudsql_iam_authentication=on
```

---

## Step 2: Configure Backend for Cloud Run

### Create `.env.cloud` file

```bash
# backend/.env.cloud
ANTHROPIC_API_KEY=your_anthropic_key
GEMINI_API_KEY=your_gemini_key
DEEPSEEK_API_KEY=your_deepseek_key
DEBUG=False
PORT=8080
PROJECT_ROOT=/workspace
UPLOAD_DIR=/workspace/uploads
EMBEDDINGS_CACHE=/workspace/cache

# Cloud SQL connection
POSTGRES_HOST=/cloudsql/PROJECT_ID:REGION:rag-db
POSTGRES_USER=raguser
POSTGRES_PASSWORD=your_password
POSTGRES_DB=ragdb
USE_POSTGRES=True
CLOUD_SQL_MODE=True
```

### Create `backend/Dockerfile.cloud`

```dockerfile
FROM python:3.11-slim

WORKDIR /workspace

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY . .

# Use volumes for uploads
RUN mkdir -p /workspace/uploads /workspace/cache

# Run with gunicorn for Cloud Run
CMD exec gunicorn --bind :$PORT --workers 1 --timeout 3600 app.main:app
```

**Update requirements.txt:**
```bash
# Add to backend/requirements.txt
gunicorn>=21.0
```

### Update backend connection code

In [backend/app/config.py](backend/app/config.py), add Cloud SQL support:

```python
import os

CLOUD_SQL_MODE = os.getenv("CLOUD_SQL_MODE", "False").lower() == "true"

if CLOUD_SQL_MODE:
    # Cloud SQL Unix socket
    DATABASE_URL = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@{os.getenv('POSTGRES_HOST')}/{os.getenv('POSTGRES_DB')}"
else:
    # Local/regular connection
    DATABASE_URL = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@{os.getenv('POSTGRES_HOST')}:{os.getenv('POSTGRES_PORT', 5432)}/{os.getenv('POSTGRES_DB')}"
```

---

## Step 3: Deploy Backend to Cloud Run

### Set up Artifact Registry

```bash
# Enable Artifact Registry API
gcloud services enable artifactregistry.googleapis.com

# Create repository
gcloud artifacts repositories create rag-repo \
  --repository-format=docker \
  --location=$GCP_REGION

# Configure Docker auth
gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
```

### Build and push backend image

```bash
# Build
docker build -t $GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-backend:latest \
  -f backend/Dockerfile.cloud \
  ./backend

# Push
docker push $GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-backend:latest
```

### Deploy to Cloud Run

```bash
# Enable Cloud Run API
gcloud services enable run.googleapis.com

# Deploy backend
gcloud run deploy rag-backend \
  --image=$GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-backend:latest \
  --platform=managed \
  --region=$GCP_REGION \
  --memory=2Gi \
  --timeout=3600 \
  --no-allow-unauthenticated \
  --set-env-vars="ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY,GEMINI_API_KEY=$GEMINI_API_KEY,DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY,POSTGRES_HOST=/cloudsql/$PROJECT_ID:$GCP_REGION:rag-db,POSTGRES_USER=raguser,POSTGRES_PASSWORD=$DB_PASSWORD,POSTGRES_DB=ragdb,CLOUD_SQL_MODE=True" \
  --add-cloudsql-instances=$PROJECT_ID:$GCP_REGION:rag-db

# Get service URL
gcloud run services describe rag-backend --region=$GCP_REGION --format='value(status.url)'
```

---

## Step 4: Deploy Frontend to Cloud Run (or Static)

### Option A: Cloud Run (Dynamic)

```bash
# Build frontend for production
cd frontend
npm run build

# Create frontend Dockerfile
cat > Dockerfile.cloud <<EOF
FROM node:20-alpine

WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production

COPY .next ./.next
COPY public ./public
COPY next.config.js ./

EXPOSE 3000
CMD ["npm", "start"]
EOF

# Build and push
docker build -t $GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-frontend:latest \
  -f Dockerfile.cloud \
  .

docker push $GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-frontend:latest

# Deploy
gcloud run deploy rag-frontend \
  --image=$GCP_REGION-docker.pkg.dev/$PROJECT_ID/rag-repo/rag-frontend:latest \
  --platform=managed \
  --region=$GCP_REGION \
  --memory=512Mi \
  --set-env-vars="NEXT_PUBLIC_BACKEND_URL=$(gcloud run services describe rag-backend --region=$GCP_REGION --format='value(status.url)')" \
  --allow-unauthenticated
```

### Option B: Cloud Storage + CDN (Cheapest, static only)

```bash
# Build frontend as static
npm run build
npm run export  # If configured for static export

# Create bucket
gsutil mb gs://$PROJECT_ID-frontend

# Upload
gsutil -m cp -r out/* gs://$PROJECT_ID-frontend/

# Make public
gsutil iam ch allUsers:objectViewer gs://$PROJECT_ID-frontend

# Enable Cloud CDN on bucket (via Console or gcloud)
gcloud compute backend-buckets create frontend-bucket \
  --gcs-uri-base=gs://$PROJECT_ID-frontend \
  --enable-cdn
```

---

## Step 5: Set Up Load Balancer (Optional, for unified URL)

```bash
# Create external IP
gcloud compute addresses create rag-ip --global

# Create backend services for Cloud Run
# (This routes traffic to both frontend & backend)

# Get the IP
gcloud compute addresses describe rag-ip --global
```

---

## Step 6: Configure Environment Variables in Cloud Run

```bash
# Backend environment variables
gcloud run services update rag-backend \
  --update-env-vars ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
  --region=$GCP_REGION

# Frontend environment variables
gcloud run services update rag-frontend \
  --update-env-vars NEXT_PUBLIC_BACKEND_URL=https://rag-backend-xxx.run.app \
  --region=$GCP_REGION
```

---

## Step 7: Monitor & Logs

```bash
# View logs
gcloud run services logs read rag-backend --region=$GCP_REGION --limit 50

# View metrics
gcloud run services describe rag-backend --region=$GCP_REGION

# Set up Cloud Monitoring alerts
gcloud monitoring alert-policies create \
  --notification-channels=CHANNEL_ID \
  --display-name="RAG Backend High Error Rate"
```

---

## Cost Estimation (Monthly)

| Service | Cost |
|---------|------|
| Cloud Run (Backend): 1M requests | ~$6 |
| Cloud Run (Frontend): 1M requests | ~$3 |
| Cloud SQL (db-f1-micro) | ~$10 |
| Storage (uploads, logs) | ~$2 |
| **Total (low traffic)** | **~$21/month** |

**Scale at 10M requests/month:**
- Cloud Run: ~$60
- Cloud SQL: ~$15
- **Total: ~$75/month**

---

## Troubleshooting

### Cloud SQL Connection Failed
```bash
# Check Cloud SQL instance
gcloud sql instances describe rag-db

# Get connection string
gcloud sql instances describe rag-db --format='value(connectionName)'

# Test connection from Cloud Run
gcloud run services update rag-backend \
  --add-cloudsql-instances=$PROJECT_ID:$GCP_REGION:rag-db
```

### Request Timeout (>15 min)
- Cloud Run max: 3600 seconds (1 hour)
- For longer queries, consider **Vertex AI Jobs** or **Pub/Sub** for async

### High Memory Usage
```bash
# Increase memory
gcloud run deploy rag-backend \
  --update-env-vars ... \
  --memory=4Gi
```

---

## Cleanup (Delete All Resources)

```bash
# Delete Cloud Run services
gcloud run services delete rag-backend --region=$GCP_REGION
gcloud run services delete rag-frontend --region=$GCP_REGION

# Delete Cloud SQL
gcloud sql instances delete rag-db

# Delete Artifact Registry
gcloud artifacts repositories delete rag-repo --location=$GCP_REGION

# Delete storage
gsutil -m rm -r gs://$PROJECT_ID-frontend
```

---

## Next Steps

1. Set up **CI/CD pipeline** with Cloud Build for auto-deployment on git push
2. Configure **Identity and Access Management (IAM)** for production
3. Enable **Cloud Armor** for DDoS protection
4. Set up **Cloud Trace** for performance monitoring
