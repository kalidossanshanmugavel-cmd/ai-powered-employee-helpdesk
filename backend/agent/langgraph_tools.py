import json
from typing import Annotated, Any

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from agent.tools import HelpdeskBusinessService


business_service = HelpdeskBusinessService()


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, default=str)


@tool

def search_policy_documents_tool(
    question: str,
) -> str:
    """Search internal company policy documents for an employee's question."""
    return _json(business_service.search_policy(question))


@tool

def get_employee_details_tool(
    state: Annotated[dict, InjectedState],
    employee_code: str | None = None,
) -> str:
    """Get the authenticated employee's details. HR/Admin/IT may specify an employee code."""
    result = business_service.employee_details(state["db"], state["current_user"], employee_code)
    return _json(result)


@tool

def create_helpdesk_ticket_tool(
    state: Annotated[dict, InjectedState],
    subject: str,
    description: str,
    priority: str = "Medium",
    employee_code: str | None = None,
) -> str:
    """Create a support ticket only after the employee explicitly requests it."""
    result = business_service.create_ticket(state["db"], state["current_user"], subject, description, priority, employee_code)
    return _json(result)


@tool

def view_helpdesk_tickets_tool(
    state: Annotated[dict, InjectedState],
    employee_code: str | None = None,
    status: str | None = None,
) -> str:
    """List helpdesk tickets. Employees can view only their own tickets."""
    result = business_service.list_tickets(state["db"], state["current_user"], employee_code, status)
    return _json(result)


@tool

def close_helpdesk_ticket_tool(
    state: Annotated[dict, InjectedState],
    ticket_no: str,
) -> str:
    """Close a ticket when the authenticated user's role permits it."""
    result = business_service.close_ticket(state["db"], state["current_user"], ticket_no)
    return _json(result)


@tool

def update_helpdesk_ticket_tool(
    state: Annotated[dict, InjectedState],
    ticket_no: str,
    priority: str,
) -> str:
    """Change a ticket's priority, subject to ticket ownership and RBAC."""
    result = business_service.update_ticket_priority(state["db"], state["current_user"], ticket_no, priority)
    return _json(result)


helpdesk_tools = [
    search_policy_documents_tool,
    get_employee_details_tool,
    create_helpdesk_ticket_tool,
    view_helpdesk_tickets_tool,
    close_helpdesk_ticket_tool,
    update_helpdesk_ticket_tool,
]
