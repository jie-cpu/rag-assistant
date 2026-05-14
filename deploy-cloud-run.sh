#!/bin/bash

# Cloud Run Deployment Script for RAG Assistant
# Usage: ./deploy.sh [backend|frontend|all]

set -e

# Configuration
PROJECT_ID=${GCP_PROJECT_ID:-$(gcloud config get-value project)}
GCP_REGION=${GCP_REGION:-us-central1}
ARTIFACT_REGISTRY=rag-repo

echo "📦 Cloud Run Deployment Script"
echo "Project ID: $PROJECT_ID"
echo "Region: $GCP_REGION"
echo ""

# Enable required APIs
enable_apis() {
    echo "🔧 Enabling GCP APIs..."
    gcloud services enable \
        run.googleapis.com \
        artifactregistry.googleapis.com \
        sqladmin.googleapis.com \
        compute.googleapis.com \
        --project=$PROJECT_ID
}

# Configure artifact registry
setup_artifact_registry() {
    echo "📝 Setting up Artifact Registry..."
    
    if ! gcloud artifacts repositories describe $ARTIFACT_REGISTRY \
        --location=$GCP_REGION \
        --project=$PROJECT_ID &>/dev/null; then
        
        gcloud artifacts repositories create $ARTIFACT_REGISTRY \
            --repository-format=docker \
            --location=$GCP_REGION \
            --project=$PROJECT_ID
        echo "✅ Artifact Registry created"
    else
        echo "✅ Artifact Registry already exists"
    fi
    
    gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
}

# Build and push backend
deploy_backend() {
    echo ""
    echo "🚀 Building and deploying backend..."
    
    BACKEND_IMAGE="$GCP_REGION-docker.pkg.dev/$PROJECT_ID/$ARTIFACT_REGISTRY/rag-backend:latest"
    
    echo "Building image: $BACKEND_IMAGE"
    docker build -t $BACKEND_IMAGE \
        -f backend/Dockerfile \
        ./backend
    
    echo "Pushing to registry..."
    docker push $BACKEND_IMAGE
    
    echo "Deploying to Cloud Run..."
    gcloud run deploy rag-backend \
        --image=$BACKEND_IMAGE \
        --platform=managed \
        --region=$GCP_REGION \
        --memory=2Gi \
        --timeout=3600 \
        --max-instances=10 \
        --no-allow-unauthenticated \
        --project=$PROJECT_ID \
        --add-cloudsql-instances=$PROJECT_ID:$GCP_REGION:rag-db \
        --set-env-vars="POSTGRES_HOST=/cloudsql/$PROJECT_ID:$GCP_REGION:rag-db,POSTGRES_USER=raguser,POSTGRES_PASSWORD=$DB_PASSWORD,POSTGRES_DB=ragdb,USE_POSTGRES=True,ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY,GEMINI_API_KEY=$GEMINI_API_KEY,DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY"
    
    BACKEND_URL=$(gcloud run services describe rag-backend \
        --region=$GCP_REGION \
        --format='value(status.url)' \
        --project=$PROJECT_ID)
    
    echo "✅ Backend deployed: $BACKEND_URL"
}

# Build and push frontend
deploy_frontend() {
    echo ""
    echo "🚀 Building and deploying frontend..."
    
    FRONTEND_IMAGE="$GCP_REGION-docker.pkg.dev/$PROJECT_ID/$ARTIFACT_REGISTRY/rag-frontend:latest"
    
    echo "Building Next.js app..."
    cd frontend
    npm run build
    cd ..
    
    echo "Building Docker image: $FRONTEND_IMAGE"
    docker build -t $FRONTEND_IMAGE \
        -f frontend/Dockerfile \
        ./frontend
    
    echo "Pushing to registry..."
    docker push $FRONTEND_IMAGE
    
    # Get backend URL for environment variable
    BACKEND_URL=$(gcloud run services describe rag-backend \
        --region=$GCP_REGION \
        --format='value(status.url)' \
        --project=$PROJECT_ID 2>/dev/null || echo "https://rag-backend-xxx.run.app")
    
    echo "Deploying to Cloud Run..."
    gcloud run deploy rag-frontend \
        --image=$FRONTEND_IMAGE \
        --platform=managed \
        --region=$GCP_REGION \
        --memory=512Mi \
        --allow-unauthenticated \
        --project=$PROJECT_ID \
        --set-env-vars="NEXT_PUBLIC_BACKEND_URL=$BACKEND_URL"
    
    FRONTEND_URL=$(gcloud run services describe rag-frontend \
        --region=$GCP_REGION \
        --format='value(status.url)' \
        --project=$PROJECT_ID)
    
    echo "✅ Frontend deployed: $FRONTEND_URL"
}

# Main
case "${1:-all}" in
    backend)
        enable_apis
        setup_artifact_registry
        deploy_backend
        ;;
    frontend)
        enable_apis
        setup_artifact_registry
        deploy_frontend
        ;;
    all)
        enable_apis
        setup_artifact_registry
        deploy_backend
        deploy_frontend
        ;;
    *)
        echo "Usage: $0 [backend|frontend|all]"
        exit 1
        ;;
esac

echo ""
echo "✨ Deployment complete!"
