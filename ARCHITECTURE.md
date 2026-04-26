# 🏗️ Architecture & Technical Design

## Table of Contents
- [System Overview](#system-overview)
- [Backend Architecture](#backend-architecture)
- [Frontend Architecture](#frontend-architecture)
- [Data Flow](#data-flow)
- [Design Patterns](#design-patterns)
- [Technology Choices](#technology-choices)
- [Scalability Considerations](#scalability-considerations)

---

## System Overview

The RAG (Retrieval-Augmented Generation) system follows a clean, modular architecture with clear separation of concerns:

```
┌─────────────────────────────────────────────────────────────┐
│                        Application Layer                      │
│  ┌──────────────┐         ┌──────────────┐                 │
│  │   Frontend   │         │   Backend    │                 │
│  │  Next.js 14  │◄────────┤   FastAPI    │                 │
│  │  React 18    │  HTTP   │  Python 3.11  │                 │
│  └──────────────┘         └──────────────┘                 │
└─────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────┐
│                       Service Layer                          │
│  ┌──────────────┐         ┌──────────────┐                 │
│  │ RAG Service  │         │File Service  │                 │
│  │  (LLM + VDB) │         │  (Upload)    │                 │
│  └──────────────┘         └──────────────┘                 │
└─────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────┐
│                       Data Layer                             │
│  ┌──────────────┐         ┌──────────────┐                 │
│  │ PostgreSQL   │         │   File System│                 │
│  │  + pgvector  │         │  (PVCs)      │                 │
│  └──────────────┘         └──────────────┘                 │
└─────────────────────────────────────────────────────────────┘
```

---

## Backend Architecture

### Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application setup
│   ├── config.py               # Configuration management
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py             # Dependency injection
│   │   └── endpoints/
│   │       ├── __init__.py
│   │       ├── files.py        # File upload/delete endpoints
│   │       ├── build.py        # Index building endpoint
│   │       └── query.py        # Query endpoint (RAG/semantic)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── rag_service.py      # Core RAG logic
│   │   └── file_service.py     # File management
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py          # Pydantic models
│   └── utils/
│       ├── __init__.py
│       └── pdf_processor.py    # PDF text extraction
├── Dockerfile
├── requirements.txt
└── run.py
```

### Key Components

#### 1. FastAPI Application (`app/main.py`)

**Purpose**: Application entry point and middleware configuration

**Key Features**:
- CORS configuration for cross-origin requests
- Exception handling middleware
- Health check endpoint
- API route registration

**Design Decisions**:
- Async route handlers for concurrent request processing
- Dependency injection for service layer access
- Centralized error handling

```python
# Example: Dependency injection pattern
@app.post("/api/query")
async def query(
    request: QueryRequest,
    rag_service: RAGService = Depends(get_rag_service)
):
    return await rag_service.query(...)
```

#### 2. RAG Service (`app/services/rag_service.py`)

**Purpose**: Core business logic for retrieval and generation

**Architecture**:
- **Clean Architecture**: Separates business logic from framework concerns
- **Strategy Pattern**: Different LLM providers (DeepSeek, Gemini) via unified interface
- **Factory Pattern**: Embedding model initialization

**Key Methods**:

```python
class RAGService:
    def __init__(self):
        self._embed_model = None  # Lazy initialization
        self._init_settings()
    
    def _get_embed_model(self):
        """Factory method for embedding model"""
        if not self._embed_model:
            self._embed_model = HuggingFaceEmbedding(
                model_name=settings.EMBEDDING_MODEL
            )
        return self._embed_model
    
    def query(self, question: str, mode: str, provider: str):
        """Unified query interface for both modes"""
        if mode == "semantic_search":
            return self._semantic_search(question)
        elif mode == "rag":
            return self._rag_query(question, provider)
```

**LLM Integration Strategy**:
- **No Wrapper Dependencies**: Direct API calls to avoid version conflicts
- **OpenAI SDK**: Used for DeepSeek (OpenAI-compatible)
- **Google Generative AI SDK**: Used for Gemini (v1, stable API)

```python
# Direct API call pattern (no llama-index LLM wrappers)
if provider == "deepseek":
    client = OpenAI(api_key=settings.DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
    response = client.chat.completions.create(...)
elif provider == "gemini":
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash-lite')
    response = model.generate_content(...)
```

#### 3. Configuration Management (`app/config.py`)

**Purpose**: Centralized configuration with environment variable support

**Pattern**: Singleton pattern with lazy evaluation

```python
class Settings(BaseSettings):
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 20
    SIMILARITY_TOP_K: int = 5
    USE_POSTGRES: bool = True

settings = Settings()
```

#### 4. PDF Processing (`app/utils/pdf_processor.py`)

**Purpose**: Multi-library PDF text extraction with fallback

**Pattern**: Chain of Responsibility with fallback

```python
def extract_text_with_pdfplumber(file_path: str) -> str:
    # Primary extraction method
    
def extract_text_with_pymupdf(file_path: str) -> str:
    # Fallback method 1
    
def extract_text_with_pypdf(file_path: str) -> str:
    # Fallback method 2
```

---

## Frontend Architecture

### Project Structure

```
frontend/
├── src/
│   └── app/
│       ├── page.tsx             # Main application component
│       ├── layout.tsx          # Root layout
│       └── globals.css         # Global styles
├── public/
├── Dockerfile
├── next.config.js
├── tailwind.config.js
└── package.json
```

### Key Components

#### 1. Main Component (`src/app/page.tsx`)

**Architecture**: Single-page application with React state management

**State Management**:
- **Local State**: React hooks for UI state (sidebar, settings, etc.)
- **Session State**: Chat sessions stored in memory (can be extended to localStorage)
- **API State**: Direct API calls with loading/error states

**Key State Variables**:

```typescript
// File management
const [files, setFiles] = useState<string[]>([])
const [dragOver, setDragOver] = useState(false)

// RAG state
const [ragReady, setRagReady] = useState(false)
const [buildProgress, setBuildProgress] = useState(0)
const [buildMessage, setBuildMessage] = useState('')

// Chat state
const [messages, setMessages] = useState<Message[]>([])
const [chatSessions, setChatSessions] = useState<ChatSession[]>([])
const [currentSessionId, setCurrentSessionId] = useState<string>('')

// UI state
const [sidebarOpen, setSidebarOpen] = useState(true)
const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
const [useLLM, setUseLLM] = useState(false)
const [llmProvider, setLlmProvider] = useState('deepseek')
```

#### 2. Chat Session Management

**Pattern**: Repository pattern for session CRUD operations

```typescript
interface ChatSession {
  id: string
  name: string
  messages: Message[]
  createdAt: number
}

// Session operations
const createNewChat = () => { /* ... */ }
const switchSession = (sessionId: string) => { /* ... */ }
const renameSession = (sessionId: string, newName: string) => { /* ... */ }
const deleteSession = (sessionId: string) => { /* ... */ }
```

**Auto-naming Strategy**: First user question becomes session name (truncated to 30 chars)

#### 3. Source Processing

**Pattern**: Functional programming for data transformation

```typescript
// Deduplication by file name
const deduplicateSources = (sources: Source[]): Source[] => {
  const grouped = sources.reduce((acc, source) => {
    const key = source.file_name
    if (!acc[key]) acc[key] = []
    acc[key].push(source)
    return acc
  }, {} as Record<string, Source[]>)
  
  // Aggregate page numbers and sort
  return Object.entries(grouped).map(([file_name, items]) => ({
    file_name,
    content: items[0].content,
    score: Math.max(...items.map(s => s.score)),
    page_labels: [...new Set(items.map(s => s.page_label).filter(Boolean))]
      .sort((a, b) => parseInt(a) - parseInt(b))
  }))
}

// Query highlighting with regex
const highlightText = (text: string, query: string): string => {
  const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const regex = new RegExp(`(${escapedQuery})`, 'gi')
  return text.replace(regex, '<mark class="bg-yellow-200">$1</mark>')
}
```

#### 4. Responsive Design

**Pattern**: Mobile-first with Tailwind CSS breakpoints

```typescript
// Sidebar behavior
<div className={`${sidebarOpen ? 'w-80' : 'w-0'} ${mobileMenuOpen ? 'fixed' : 'relative'}`}>

// Responsive breakpoints
className="p-4 lg:p-6"  // More padding on larger screens
className="text-sm lg:text-base"  // Larger text on desktop
```

---

## Data Flow

### Document Upload Flow

```
User Upload File
    ↓
Frontend: Drag & Drop / File Input
    ↓
POST /api/files/upload (multipart/form-data)
    ↓
Backend: FileService.save_file()
    ↓
Store in /app/uploaded_files (PVC)
    ↓
Return file list to frontend
```

### Index Building Flow

```
User Clicks "Build Index"
    ↓
POST /api/build
    ↓
Backend: RAGService.build()
    ↓
For each file:
  1. Extract text (PDF → TXT)
  2. Chunk documents (512 tokens, 20 overlap)
  3. Generate embeddings (BAAI/bge-small-en-v1.5)
  4. Store in PostgreSQL (pgvector)
    ↓
Progress callback updates frontend
    ↓
Set ragReady = true
```

### Query Flow (RAG Mode)

```
User Submits Question
    ↓
POST /api/query { question, mode: "rag", llm_provider }
    ↓
Backend: RAGService.query()
    ↓
1. Generate query embedding
    ↓
2. Vector similarity search (PostgreSQL pgvector)
    ↓
3. Retrieve top-K chunks (K=5)
    ↓
4. Construct prompt: context + question
    ↓
5. Call LLM API (DeepSeek/Gemini)
    ↓
6. Return: answer + sources with scores
    ↓
Frontend: Display message with collapsible sources
```

### Query Flow (Semantic Search Mode)

```
User Submits Question
    ↓
POST /api/query { question, mode: "semantic_search" }
    ↓
Backend: RAGService.query()
    ↓
1. Generate query embedding
    ↓
2. Vector similarity search (PostgreSQL pgvector)
    ↓
3. Retrieve top-K chunks (K=5)
    ↓
4. Return: sources only (no LLM call)
    ↓
Frontend: Display sources with scores
```

---

## Design Patterns

### 1. Dependency Injection

**Backend**: FastAPI Depends() for service injection

```python
def get_rag_service() -> RAGService:
    return RAGService()

@app.post("/api/query")
async def query(
    request: QueryRequest,
    rag_service: RAGService = Depends(get_rag_service)
):
    return await rag_service.query(...)
```

**Benefits**:
- Testability (easy to mock services)
- Loose coupling
- Single responsibility

### 2. Repository Pattern

**Backend**: Service layer abstracts data access

```python
class RAGService:
    def build(self, documents_path: str, progress_callback: Callable):
        # Abstracts index building logic
        # Caller doesn't need to know about LlamaIndex internals
```

### 3. Strategy Pattern

**Backend**: Different LLM providers via unified interface

```python
def _call_llm(self, prompt: str, provider: str) -> str:
    if provider == "deepseek":
        return self._call_deepseek(prompt)
    elif provider == "gemini":
        return self._call_gemini(prompt)
```

### 4. Observer Pattern

**Backend-Frontend**: Progress callbacks for long-running operations

```python
# Backend
def build(self, progress_callback: Callable[[int, str], None]):
    for i, chunk in enumerate(chunks):
        progress_callback(i / total * 100, f"Processing chunk {i}")

# Frontend
const buildRAG = async () => {
  const onProgress = (progress: number, message: string) => {
    setBuildProgress(progress)
    setBuildMessage(message)
  }
  await axios.post('/api/build', {}, { params: { onProgress } })
}
```

### 5. Factory Pattern

**Backend**: Embedding model initialization

```python
def _get_embed_model(self):
    if not self._embed_model:
        self._embed_model = HuggingFaceEmbedding(...)
    return self._embed_model
```

### 6. Component Pattern

**Frontend**: Modular UI components

```typescript
// Collapsible source list
{showSources && (
  <div className="collapsible-sources">
    <button onClick={() => setShowSources(!showSources)}>
      {showSources ? <ChevronDown /> : <ChevronRight />}
    </button>
    {showSources && <SourceList sources={sources} />}
  </div>
)}
```

---

## Technology Choices

### Backend Technology Stack

| Technology | Rationale |
|------------|-----------|
| **FastAPI** | Async support, automatic OpenAPI docs, type hints |
| **LlamaIndex** | Powerful RAG framework, flexible index management |
| **PostgreSQL + pgvector** | Mature, reliable, vector similarity search |
| **BAAI/bge-small-en-v1.5** | Fast, accurate, small footprint (384 dims) |
| **Direct API calls** | Avoid wrapper dependencies, control over API versions |
| **Pydantic** | Type validation, automatic API documentation |

### Frontend Technology Stack

| Technology | Rationale |
|------------|-----------|
| **Next.js 14** | App Router, SSR/SSG, excellent DX |
| **React 18** | Hooks, concurrent features, large ecosystem |
| **Tailwind CSS** | Utility-first, responsive design, small bundle |
| **Lucide React** | Lightweight icons, tree-shakeable |
| **Axios** | Promise-based HTTP client, interceptors |

### Infrastructure Technology Stack

| Technology | Rationale |
|------------|-----------|
| **Kubernetes** | Industry standard, cloud-agnostic, scalable |
| **Docker** | Containerization, consistency across environments |
| **PostgreSQL** | ACID compliance, pgvector extension |
| **AWS EKS** | Managed Kubernetes, AWS integration |
| **AWS ECR** | Private Docker registry, IAM integration |
| **AWS Secrets Manager** | Secure secret storage, rotation support |

---

## Scalability Considerations

### Backend Scalability

1. **Horizontal Scaling**
   - FastAPI async allows handling concurrent requests
   - Stateless design enables horizontal pod scaling
   - PostgreSQL connection pooling (SQLAlchemy)

2. **Database Optimization**
   - pgvector IVFFlat index for fast similarity search
   - Connection pooling to reduce overhead
   - Read replicas for query scaling (future enhancement)

3. **Caching Strategy**
   - Embeddings cache to avoid recomputation
   - Future: Redis for session caching

### Frontend Scalability

1. **Performance**
   - Next.js code splitting
   - Lazy loading of components
   - Memoization with React hooks

2. **State Management**
   - Current: In-memory state
   - Future: Redux/Zustand for complex state
   - Future: localStorage/sessionStorage for persistence

### Infrastructure Scalability

1. **Kubernetes**
   - Horizontal Pod Autoscaler (HPA) based on CPU/memory
   - Vertical Pod Autoscaler (VPA) for resource optimization
   - Pod Disruption Budgets for availability

2. **Storage**
   - PVCs for persistent data
   - Future: S3 for file storage (cheaper, more scalable)
   - Future: RDS Aurora for PostgreSQL (multi-AZ)

3. **Load Balancing**
   - Kubernetes Service (ClusterIP)
   - AWS ALB for external traffic
   - Future: CDN (CloudFront) for static assets

---

## Future Enhancements

### Backend
- [ ] Add authentication (JWT/OAuth2)
- [ ] Implement rate limiting
- [ ] Add streaming responses for LLM
- [ ] Support more document formats
- [ ] Add multi-user support
- [ ] Implement caching layer (Redis)

### Frontend
- [ ] Add dark mode toggle
- [ ] Implement voice input
- [ ] Add export chat history
- [ ] Support multiple languages
- [ ] Add offline support (PWA)
- [ ] Implement real-time collaboration

### Infrastructure
- [ ] Add CI/CD pipeline (GitHub Actions)
- [ ] Implement monitoring (Prometheus/Grafana)
- [ ] Add distributed tracing (OpenTelemetry)
- [ ] Implement log aggregation (ELK/CloudWatch)
- [ ] Add automated backups
- [ ] Implement disaster recovery
