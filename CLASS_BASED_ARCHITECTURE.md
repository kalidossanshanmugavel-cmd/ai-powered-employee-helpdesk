# Employee Helpdesk – Class-Based Backend Guide

## Design principle

FastAPI endpoint functions are thin controllers. They validate HTTP input, receive dependencies, and delegate application work to service objects. The business logic is organized into Python classes so that it can be tested and reused independently of HTTP routes.

## Request flow

1. React sends a request to FastAPI.
2. `AuthService` validates the JWT cookie and resolves the active user.
3. FastAPI injects the SQLAlchemy session through `DatabaseManager.get_session()`.
4. The route delegates to `TicketService`, `EmployeeService`, `DashboardService`, `DocumentService`, or `PermissionService`.
5. For `/api/chat`, `HelpdeskAgentGraph` invokes the LangGraph single-agent workflow.
6. The agent selects a tool; `HelpdeskBusinessService` performs the operation and checks role/ownership rules.
7. Policy questions use `PolicyRAGService`: load text files, split them into chunks, create SentenceTransformer embeddings, store vectors in FAISS, and retrieve the most relevant policy chunks.
8. Gemini uses the tool results and conversation context to prepare the response.

## Important classes

- `DatabaseManager`: creates the SQLAlchemy engine and session factory. Each request gets a session that is closed after the request.
- `AuthService`: handles password verification, JWT generation and validation, and HttpOnly cookie operations.
- `TicketService`: creates, lists, updates, closes, and serializes tickets while applying RBAC.
- `EmployeeService`: reads employee and department data.
- `DashboardService`: calculates dashboard metrics and recent tickets.
- `HelpdeskBusinessService`: provides class methods for the tools exposed to LangGraph.
- `HelpdeskAgentGraph`: owns the compiled LangGraph workflow and invokes it for each chat request.
- `PolicyRAGService`: provides a class interface for document loading, vector index creation, semantic search, and index rebuilding.
- `DatabaseSeeder`: initializes demonstration data at application startup.

## RAG pipeline

`data/documents/*.txt` → LangChain document loading → `RecursiveCharacterTextSplitter` → SentenceTransformer (`all-MiniLM-L6-v2`) embeddings → FAISS vector store → similarity search → top policy chunks returned to the agent.

The vector index is in memory and is rebuilt after a backend restart. The first run may download the SentenceTransformer model. Gemini is used by the agent for reasoning and response generation.

## Run locally

1. Create PostgreSQL database `employee_helpdesk`.
2. Copy `.env.example` to `.env` and configure `DATABASE_URL`, `JWT_SECRET_KEY`, and `GEMINI_API_KEY`.
3. From `backend/`, install dependencies with `pip install -r ../requirements.txt`.
4. Start API: `uvicorn main:app --reload`.
5. From `frontend/`, run `npm install` and `npm run dev`.
6. Open `http://localhost:5173`; API docs are at `http://localhost:8000/docs`.

## Note about class-based design

The backend's application and business logic use classes. FastAPI route handlers are intentionally kept as regular functions because they are HTTP controller functions registered with FastAPI dependency injection. React components remain function components using Hooks.
