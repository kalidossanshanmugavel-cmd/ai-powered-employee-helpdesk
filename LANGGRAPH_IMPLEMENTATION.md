# Employee Helpdesk - Single Agent LangGraph Integration

## What changed

The existing FastAPI, React, SQLAlchemy models, PostgreSQL access, JWT authentication, RBAC checks, ticket business functions, and policy retrieval implementation are retained.

The chat endpoint now invokes one LangGraph agent. The graph contains:

- `agent`: one Gemini-powered reasoning node that decides whether to answer directly or call a tool.
- `tools`: a `ToolNode` that executes the selected helpdesk tool.
- A conditional edge that routes tool calls to `tools` and ordinary answers to `END`.
- An edge from `tools` back to `agent`, allowing Gemini to interpret tool results and respond.

There are no separate HR, IT, ticket, or supervisor agents.

## New files

- `backend/agent/state.py`: request-scoped graph state.
- `backend/agent/prompts.py`: single-agent system instructions.
- `backend/agent/langgraph_tools.py`: LangChain tool wrappers around the existing business functions.
- `backend/agent/graph.py`: LangGraph construction and FastAPI adapter.

## Updated files

- `backend/main.py`: `/api/chat` now calls `run_langgraph_helpdesk_agent`.
- `requirements.txt`: adds `langgraph` and `langchain-google-genai`.

The old `backend/agent/agent.py` is retained as a reference but is no longer used by the chat endpoint.

## Install

From the project root:

```bash
pip install -r requirements.txt
```

Ensure `.env` contains:

```env
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/employee_helpdesk
```

## Run

From `backend/`:

```bash
uvicorn main:app --reload
```

The existing React client continues to call `/api/chat` with `message`, `preferred_intent`, and `last_ticket_no`. The response retains `answer`, `source`, `tool`, and `ticket_no` fields.

## Security notes

- Existing helper functions in `agent/tools.py` continue to enforce role and ownership checks.
- The authenticated `current_user` and request-scoped SQLAlchemy `db` session are injected into tools from graph state. The model does not choose the authenticated identity.
- No checkpointer is configured because the graph state contains a live SQLAlchemy Session and authenticated ORM object. Do not persist these objects in checkpoint state.
- `last_ticket_no` remains a UI-supplied conversation hint, as in the original app. The ticket tools still validate ownership and role. For stronger production guarantees, store conversation-to-ticket references server-side.

## Validation

The modified Python files passed Python syntax compilation. A live end-to-end test still requires installing the new dependencies, configuring a working Gemini API key, and connecting to the project's PostgreSQL database.


RAG retrieval uses LangChain, SentenceTransformer embeddings and FAISS. Gemini remains the agent LLM only. See `RAG_LANGCHAIN_SENTENCE_TRANSFORMERS.md`.

## Class-based graph interface

`backend/agent/graph.py` exposes `HelpdeskAgentGraph`. The FastAPI chat endpoint calls its class-backed runner through `run_langgraph_helpdesk_agent()`. The compiled workflow still contains one reasoning agent node and a tool-execution node.
