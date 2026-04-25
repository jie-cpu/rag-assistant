# Kubernetes Deployment Guide

This guide provides step-by-step instructions for deploying the Hybrid RAG application to Kubernetes.

## Prerequisites

- Kubernetes cluster (GKE, EKS, AKS, or local minikube/kind)
- kubectl configured to communicate with your cluster
- Docker installed for building images
- Container registry (GCR, ECR, or Docker Hub)
- API keys for Gemini and/or Anthropic (for RAG mode)

## Step 1: Prepare Container Registry

### Google Container Registry (GCR)

```bash
# Authenticate with GCR
gcloud auth configure-docker gcr.io
```

### Amazon ECR

```bash
# Login to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com
```

### Docker Hub

```bash
docker login
```

## Step 2: Build Docker Images

### Backend Image

```bash
cd /path/to/rag-k8s
docker build -t YOUR_REGISTRY/rag-backend:latest backend/
docker push YOUR_REGISTRY/rag-backend:latest
```

### Frontend Image

```bash
docker build -t YOUR_REGISTRY/rag-frontend:latest frontend/
docker push YOUR_REGISTRY/rag-frontend:latest
```

## Step 3: Update Kubernetes Manifests

Replace `YOUR_REGISTRY` and `PROJECT_ID` in the manifest files with your actual values:

```bash
# Update backend-deployment.yaml
sed -i 's/gcr.io\/PROJECT_ID/YOUR_REGISTRY/g' k8s/backend-deployment.yaml

# Update frontend-deployment.yaml
sed -i 's/gcr.io\/PROJECT_ID/YOUR_REGISTRY/g' k8s/frontend-deployment.yaml
```

## Step 4: Create Kubernetes Secrets

Create a secret for your API keys:

```bash
kubectl create namespace rag-k8s

kubectl create secret generic rag-secrets \
  --from-literal=gemini-api-key=YOUR_GEMINI_API_KEY \
  --from-literal=anthropic-api-key=YOUR_ANTHROPIC_API_KEY \
  -n rag-k8s
```

Or edit the existing secret file:

```bash
nano k8s/secret.yaml
# Update with your actual API keys
kubectl apply -f k8s/secret.yaml -n rag-k8s
```

## Step 5: Deploy to Kubernetes

```bash
# Deploy ConfigMap
kubectl apply -f k8s/configmap.yaml -n rag-k8s

# Deploy Weaviate vector database
kubectl apply -f k8s/weaviate-deployment.yaml -n rag-k8s
kubectl apply -f k8s/weaviate-service.yaml -n rag-k8s

# Wait for Weaviate to be ready
kubectl wait --for=condition=ready pod -l app=weaviate -n rag-k8s --timeout=300s

# Deploy backend
kubectl apply -f k8s/backend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/backend-service.yaml -n rag-k8s

# Deploy frontend
kubectl apply -f k8s/frontend-deployment.yaml -n rag-k8s
kubectl apply -f k8s/frontend-service.yaml -n rag-k8s
```

## Step 6: Verify Deployment

```bash
# Check pod status
kubectl get pods -n rag-k8s

# Check services
kubectl get svc -n rag-k8s

# View logs
kubectl logs -f deployment/rag-backend -n rag-k8s
kubectl logs -f deployment/rag-frontend -n rag-k8s
```

## Step 7: Access the Application

### Using LoadBalancer (Cloud Providers)

```bash
# Get the external IP
kubectl get svc rag-frontend -n rag-k8s

# Access via http://EXTERNAL_IP
```

### Using NodePort (Local Clusters)

```bash
# Get the node port
kubectl get svc rag-frontend -n rag-k8s

# Access via http://NODE_IP:NODE_PORT
```

### Using Port Forwarding (Development)

```bash
# Forward frontend port
kubectl port-forward svc/rag-frontend 3000:80 -n rag-k8s

# Access at http://localhost:3000
```

### Using minikube

```bash
minikube service rag-frontend -n rag-k8s
```

## Scaling the Application

```bash
# Scale backend
kubectl scale deployment rag-backend --replicas=3 -n rag-k8s

# Scale frontend
kubectl scale deployment rag-frontend --replicas=2 -n rag-k8s
```

## Updating the Application

```bash
# Build and push new images
docker build -t YOUR_REGISTRY/rag-backend:v2 backend/
docker push YOUR_REGISTRY/rag-backend:v2

# Update deployment image
kubectl set image deployment/rag-backend rag-backend=YOUR_REGISTRY/rag-backend:v2 -n rag-k8s

# Watch rollout status
kubectl rollout status deployment/rag-backend -n rag-k8s
```

## Troubleshooting

### Weaviate Database Issues

```bash
# Check Weaviate status
kubectl get pods -l app=weaviate -n rag-k8s

# Check Weaviate logs
kubectl logs -f deployment/weaviate -n rag-k8s

# Test Weaviate connectivity
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- curl http://weaviate:8080/v1/.well-known/ready
```

**Note**: The current Weaviate deployment uses `emptyDir` for persistence, which means data is lost when the pod is restarted. For production, consider:
- Using a PersistentVolumeClaim (PVC) with a cloud storage class
- Configuring Weaviate with a backup strategy
- Using a managed vector database service (e.g., Weaviate Cloud, Pinecone)

### Pods Not Starting

```bash
# Check pod status
kubectl describe pod <pod-name> -n rag-k8s

# Check logs
kubectl logs <pod-name> -n rag-k8s
```

### Service Not Accessible

```bash
# Check endpoints
kubectl get endpoints -n rag-k8s

# Test connectivity from within cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- curl http://rag-backend:8080/api/health
```

### Image Pull Errors

- Verify images are pushed to the registry
- Check image pull secrets for private registries
- Ensure image tags match deployment configuration

### Resource Issues

```bash
# Check resource usage
kubectl top pods -n rag-k8s

# Adjust resource limits in deployment manifests if needed
```

## Cleanup

```bash
# Delete all resources
kubectl delete namespace rag-k8s

# Or delete individual resources
kubectl delete -f k8s/ -n rag-k8s
```

## Production Considerations

1. **Security**
   - Use Network Policies to restrict pod communication
   - Enable RBAC for cluster access control
   - Use secrets management (e.g., Kubernetes Secrets, external secret managers)
   - Enable TLS/SSL for ingress

2. **Monitoring**
   - Install Prometheus and Grafana for monitoring
   - Set up logging aggregation (e.g., ELK, Loki)
   - Configure health checks and liveness probes

3. **High Availability**
   - Use multiple replicas for frontend and backend
   - Configure pod disruption budgets
   - Use anti-affinity rules to spread pods across nodes

4. **Resource Management**
   - Set appropriate resource requests and limits
   - Configure Horizontal Pod Autoscaler (HPA)
   - Monitor and adjust based on usage patterns

## Cloud-Specific Deployments

### Google Kubernetes Engine (GKE)

```bash
# Create GKE cluster
gcloud container clusters create rag-cluster \
  --num-nodes=3 \
  --machine-type=e2-standard-4 \
  --region=us-central1

# Get cluster credentials
gcloud container clusters get-credentials rag-cluster --region=us-central1

# Follow steps 2-7 above
```

### Amazon EKS

```bash
# Create EKS cluster using eksctl
eksctl create cluster --name rag-cluster --region us-east-1 --nodes 3

# Follow steps 2-7 above
```

### Azure Kubernetes Service (AKS)

```bash
# Create AKS cluster
az aks create --resource-group myResourceGroup \
  --name myAKSCluster \
  --node-count 3 \
  --node-vm-size Standard_DS2_v2 \
  --generate-ssh-keys

# Get cluster credentials
az aks get-credentials --resource-group myResourceGroup --name myAKSCluster

# Follow steps 2-7 above
```
