from typing import Any
from sqlalchemy.orm import Session
from models import Employee, Ticket, User
from rag.retrieval import policy_rag_service


def search_policy_documents(question: str) -> dict[str, Any]:
    return {
        "tool": "search_documents",
        "results": policy_rag_service.search(question, top_k=3),
    }


def _employee_for_user(
    db: Session,
    current_user: User,
) -> Employee | None:
    """Resolve the employee record associated with the logged-in user."""

    login_to_employee = {
        "admin@helpdesk.com": "EMP001",
        "support@helpdesk.com": "EMP004",
        "hr@helpdesk.com": "EMP003",
        "employee@helpdesk.com": "EMP001",
    }

    employee_code = login_to_employee.get(current_user.email.lower())

    if employee_code:
        employee = (
            db.query(Employee)
            .filter(Employee.employee_code == employee_code)
            .first()
        )
        if employee:
            return employee

    employee = (
        db.query(Employee)
        .filter(Employee.email.ilike(current_user.email))
        .first()
    )
    if employee:
        return employee

    return (
        db.query(Employee)
        .filter(Employee.name.ilike(current_user.name))
        .first()
    )


def get_employee_details(
    db: Session,
    current_user: User,
    employee_code: str | None = None,
) -> dict[str, Any]:
    role = current_user.role.lower()

    if employee_code:
        if role not in {"admin", "hr", "it_support"}:
            return {
                "tool": "get_employee_details",
                "found": False,
                "message": "You can view only your own employee details.",
            }

        employee = (
            db.query(Employee)
            .filter(Employee.employee_code.ilike(employee_code))
            .first()
        )
    else:
        employee = _employee_for_user(db, current_user)

    if not employee:
        return {
            "tool": "get_employee_details",
            "found": False,
            "message": "Employee record was not found.",
        }

    return {
        "tool": "get_employee_details",
        "found": True,
        "employee": {
            "employee_code": employee.employee_code,
            "name": employee.name,
            "email": employee.email,
            "designation": employee.designation,
            "department": employee.department.name,
            "location": employee.location,
            "phone": employee.phone,
        },
    }


def create_it_ticket(
    db: Session,
    current_user: User,
    subject: str,
    description: str,
    priority: str = "Medium",
    employee_code: str | None = None,
) -> dict[str, Any]:
    role = current_user.role.lower()
    requester = current_user.name

    if employee_code:
        if role not in {"admin", "it_support"}:
            return {
                "tool": "create_it_ticket",
                "created": False,
                "message": (
                    "Your role cannot create a ticket for another employee."
                ),
            }

        employee = (
            db.query(Employee)
            .filter(Employee.employee_code.ilike(employee_code))
            .first()
        )

        if not employee:
            return {
                "tool": "create_it_ticket",
                "created": False,
                "message": f"Employee {employee_code} was not found.",
            }

        requester = employee.name
    else:
        employee = _employee_for_user(db, current_user)
        if employee:
            requester = employee.name

    allowed_priorities = {
        "low": "Low",
        "medium": "Medium",
        "high": "High",
        "critical": "Critical",
    }
    normalized_priority = allowed_priorities.get(priority.strip().lower())

    if normalized_priority is None:
        return {
            "tool": "create_it_ticket",
            "created": False,
            "message": "Priority must be Low, Medium, High, or Critical.",
        }

    # Retains the existing ticket-number convention.
    # Use a database sequence for concurrency-safe numbering in production.
    next_number = 1000 + db.query(Ticket).count() + 1

    ticket = Ticket(
        ticket_no=f"HD-{next_number}",
        subject=subject,
        description=description,
        category="IT",
        priority=normalized_priority,
        status="Open",
        requester=requester,
        assignee="Unassigned",
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return {
        "tool": "create_it_ticket",
        "created": True,
        "ticket_no": ticket.ticket_no,
        "subject": ticket.subject,
        "status": ticket.status,
        "priority": ticket.priority,
        "requester": requester,
    }


def view_tickets(
    db: Session,
    current_user: User,
    employee_code: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """View tickets with role-based access and optional filters."""

    role = current_user.role.lower()
    current_employee = _employee_for_user(db, current_user)

    if role == "employee":
        if not current_employee:
            return {
                "tool": "view_tickets",
                "allowed": False,
                "message": "Employee record was not found.",
                "tickets": [],
            }

        if (
            employee_code
            and employee_code.upper()
            != current_employee.employee_code.upper()
        ):
            return {
                "tool": "view_tickets",
                "allowed": False,
                "message": "Access denied. You can only view your own tickets.",
                "tickets": [],
            }

        employee_code = current_employee.employee_code

    elif role not in {"admin", "it_support"}:
        return {
            "tool": "view_tickets",
            "allowed": False,
            "message": "Your role does not have permission to view tickets.",
            "tickets": [],
        }

    target_employee = None

    if employee_code:
        target_employee = (
            db.query(Employee)
            .filter(Employee.employee_code.ilike(employee_code))
            .first()
        )

        if not target_employee:
            return {
                "tool": "view_tickets",
                "allowed": False,
                "message": f"Employee {employee_code.upper()} was not found.",
                "tickets": [],
            }

    query = db.query(Ticket)

    if target_employee:
        query = query.filter(Ticket.requester == target_employee.name)

    if status:
        query = query.filter(Ticket.status.ilike(status.strip()))

    tickets = query.order_by(Ticket.id.desc()).all()

    return {
        "tool": "view_tickets",
        "allowed": True,
        "tickets": [
            {
                "ticket_no": ticket.ticket_no,
                "subject": ticket.subject,
                "status": ticket.status,
                "priority": ticket.priority,
                "requester": ticket.requester,
            }
            for ticket in tickets
        ],
    }


def close_ticket(
    db: Session,
    current_user: User,
    ticket_no: str,
) -> dict[str, Any]:
    if current_user.role.lower() not in {"admin", "it_support"}:
        return {
            "tool": "close_ticket",
            "closed": False,
            "message": "Your role does not have permission to close tickets.",
        }

    ticket = (
        db.query(Ticket)
        .filter(Ticket.ticket_no.ilike(ticket_no.strip()))
        .first()
    )

    if not ticket:
        return {
            "tool": "close_ticket",
            "closed": False,
            "message": "Ticket was not found.",
        }

    ticket.status = "Closed"
    db.commit()
    db.refresh(ticket)

    return {
        "tool": "close_ticket",
        "closed": True,
        "ticket_no": ticket.ticket_no,
    }


def update_ticket(
    db: Session,
    current_user: User,
    ticket_no: str,
    priority: str | None = None,
) -> dict[str, Any]:
    """Update ticket priority according to the user's role and ownership."""

    ticket = (
        db.query(Ticket)
        .filter(Ticket.ticket_no.ilike(ticket_no.strip()))
        .first()
    )

    if not ticket:
        return {
            "tool": "update_ticket",
            "updated": False,
            "message": "Ticket was not found.",
        }

    role = current_user.role.lower()

    if role == "employee":
        employee = _employee_for_user(db, current_user)

        if not employee or ticket.requester != employee.name:
            return {
                "tool": "update_ticket",
                "updated": False,
                "message": "You can update only your own tickets.",
            }

    elif role not in {"admin", "it_support"}:
        return {
            "tool": "update_ticket",
            "updated": False,
            "message": "Your role does not have permission to update tickets.",
        }

    if priority is not None:
        allowed_priorities = {
            "low": "Low",
            "medium": "Medium",
            "high": "High",
            "critical": "Critical",
        }

        normalized_priority = allowed_priorities.get(priority.strip().lower())

        if normalized_priority is None:
            return {
                "tool": "update_ticket",
                "updated": False,
                "message": "Priority must be Low, Medium, High, or Critical.",
            }

        ticket.priority = normalized_priority

    db.commit()
    db.refresh(ticket)

    return {
        "tool": "update_ticket",
        "updated": True,
        "ticket_no": ticket.ticket_no,
        "priority": ticket.priority,
        "status": ticket.status,
    }


class HelpdeskBusinessService:
    """Object-oriented façade for all database-backed agent operations."""
    def search_policy(self, question: str) -> dict[str, Any]:
        return search_policy_documents(question)

    def employee_details(self, db: Session, current_user: User, employee_code: str | None = None) -> dict[str, Any]:
        return get_employee_details(db, current_user, employee_code)

    def create_ticket(self, db: Session, current_user: User, subject: str, description: str, priority: str = "Medium", employee_code: str | None = None) -> dict[str, Any]:
        return create_it_ticket(db, current_user, subject, description, priority, employee_code)

    def list_tickets(self, db: Session, current_user: User, employee_code: str | None = None, status: str | None = None) -> dict[str, Any]:
        return view_tickets(db, current_user, employee_code, status)

    def close_ticket(self, db: Session, current_user: User, ticket_no: str) -> dict[str, Any]:
        return close_ticket(db, current_user, ticket_no)

    def update_ticket_priority(self, db: Session, current_user: User, ticket_no: str, priority: str | None = None) -> dict[str, Any]:
        return update_ticket(db, current_user, ticket_no, priority)
