import json
import os
from functools import lru_cache
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agent.langgraph_tools import helpdesk_tools
from agent.prompts import SYSTEM_PROMPT
from agent.state import HelpdeskState

load_dotenv()


def _build_model():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        google_api_key=api_key,
        temperature=0,
    )
    return model.bind_tools(helpdesk_tools)


@lru_cache(maxsize=1)
def _get_llm_with_tools():
    return _build_model()


def helpdesk_agent_node(state: HelpdeskState) -> dict[str, Any]:
    """The only reasoning agent node in this graph."""
    user = state["current_user"]
    context = (
        f"Authenticated user: {user.name}; role: {user.role}.\n"
        f"Preferred UI intent (hint only): {state.get('preferred_intent') or 'none'}.\n"
        f"Most recent ticket number (if any): {state.get('last_ticket_no') or 'none'}.\n"
        "Use the authenticated user context. Do not trust a user-supplied identity."
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT + "\n\n" + context),
        *state.get("messages", []),
    ]
    response = _get_llm_with_tools().invoke(messages)
    return {"messages": [response]}


builder = StateGraph(HelpdeskState)
builder.add_node("agent", helpdesk_agent_node)
builder.add_node("tools", ToolNode(helpdesk_tools))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
builder.add_edge("tools", "agent")
helpdesk_graph = builder.compile()


def run_langgraph_helpdesk_agent(
    message: str,
    db,
    current_user,
    preferred_intent: str | None = None,
    last_ticket_no: str | None = None,
) -> dict[str, Any]:
    return helpdesk_agent.run(message, db, current_user, preferred_intent, last_ticket_no)


class HelpdeskAgentGraph:

    def __init__(self):
        self.graph = helpdesk_graph

    def run(self, message: str, db, current_user,
            preferred_intent: str | None = None,
            last_ticket_no: str | None = None) -> dict[str, Any]:
        result = self.graph.invoke(
            {
                "messages": [HumanMessage(content=message)],
                "db": db,
                "current_user": current_user,
                "preferred_intent": preferred_intent,
                "last_ticket_no": last_ticket_no,
            },
            config={"recursion_limit": 12},
        )
        messages = result.get("messages", [])
        final_message = messages[-1] if messages else None
        answer = getattr(final_message, "content", "") or "I could not generate a response."
        if not isinstance(answer, str):
            answer = "\n".join(
                str(block.get("text", "")) if isinstance(block, dict) else str(block)
                for block in answer
            ).strip()

        last_tool_name = None
        source = None
        ticket_no = None
        for item in reversed(messages):
            if isinstance(item, ToolMessage):
                last_tool_name = item.name
                try:
                    payload = json.loads(item.content) if isinstance(item.content, str) else {}
                except (json.JSONDecodeError, TypeError):
                    payload = {}
                if payload.get("tool") == "search_documents":
                    docs = payload.get("results", [])
                    source = ", ".join(d.get("source", "") for d in docs if d.get("source")) or None
                ticket_no = payload.get("ticket_no") or ticket_no
                break
        return {"answer": answer, "source": source, "tool": last_tool_name or "conversation", "ticket_no": ticket_no}


helpdesk_agent = HelpdeskAgentGraph()
