from sqlalchemy import func, select
from sqlalchemy.orm import Session
from fastapi import HTTPException

from models import Announcement, Department, Document, Employee, Ticket, User


class TicketService:
    @staticmethod
    def serialize(ticket: Ticket) -> dict:
        return {
            "id": ticket.id, "ticket_no": ticket.ticket_no,
            "subject": ticket.subject, "description": ticket.description,
            "category": ticket.category, "priority": ticket.priority,
            "status": ticket.status, "requester": ticket.requester,
            "assignee": ticket.assignee,
            "created_at": ticket.created_at.isoformat(),
        }

    def list(self, db: Session, user: User) -> list[dict]:
        query = db.query(Ticket)
        if user.role.lower() == "employee":
            query = query.filter(Ticket.requester == user.name)
        return [self.serialize(item) for item in query.order_by(Ticket.id.desc()).all()]

    def create(self, db: Session, user: User, payload) -> dict:
        next_number = 1000 + db.query(Ticket).count() + 1
        ticket = Ticket(
            ticket_no=f"HD-{next_number}", subject=payload.subject,
            description=payload.description, category=payload.category,
            priority=payload.priority, status="Open", requester=user.name,
            assignee="Unassigned",
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        return self.serialize(ticket)

    def update(self, db: Session, user: User, ticket_id: int, payload) -> dict:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        if user.role.lower() not in {"admin", "it_support", "hr"}:
            raise HTTPException(status_code=403, detail="You do not have permission to update tickets")
        for field, value in payload.model_dump(exclude_none=True).items():
            setattr(ticket, field, value)
        db.commit()
        db.refresh(ticket)
        return self.serialize(ticket)

    def close(self, db: Session, user: User, ticket_no: str) -> dict:
        if user.role.lower() not in {"admin", "it_support"}:
            raise HTTPException(status_code=403, detail="Only Admin and IT Support roles can close tickets")
        ticket = db.query(Ticket).filter(func.lower(Ticket.ticket_no) == ticket_no.lower()).first()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        ticket.status = "Closed"
        db.commit()
        db.refresh(ticket)
        return self.serialize(ticket)


class EmployeeService:
    def list_departments(self, db: Session) -> list[dict]:
        return [{
            "id": d.id, "name": d.name, "description": d.description,
            "employee_count": db.query(Employee).filter(Employee.department_id == d.id).count(),
        } for d in db.query(Department).order_by(Department.name).all()]

    def list_employees(self, db: Session) -> list[dict]:
        return [{
            "id": e.id, "employee_code": e.employee_code, "name": e.name,
            "email": e.email, "designation": e.designation, "location": e.location,
            "phone": e.phone, "department": e.department.name,
        } for e in db.query(Employee).order_by(Employee.id).all()]


class DashboardService:
    def __init__(self, ticket_service: TicketService | None = None):
        self.ticket_service = ticket_service or TicketService()

    def get_summary(self, db: Session) -> dict:
        counts = {status: count for status, count in db.execute(
            select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
        ).all()}
        return {
            "employees": db.query(Employee).count(),
            "departments": db.query(Department).count(),
            "tickets": db.query(Ticket).count(),
            "documents": db.query(Document).count(),
            "openTickets": counts.get("Open", 0),
            "inProgressTickets": counts.get("In Progress", 0),
            "resolvedTickets": counts.get("Resolved", 0) + counts.get("Closed", 0),
            "recentTickets": [self.ticket_service.serialize(t) for t in db.query(Ticket).order_by(Ticket.id.desc()).limit(5).all()],
            "announcements": [{"id": a.id, "title": a.title, "message": a.message, "kind": a.kind} for a in db.query(Announcement).all()],
        }


class DocumentService:
    def list(self, db: Session) -> list[dict]:
        return [{
            "id": d.id, "title": d.title, "category": d.category,
            "summary": d.summary, "content": d.content,
            "updated_at": d.updated_at.isoformat(),
        } for d in db.query(Document).order_by(Document.title).all()]


class PermissionService:
    def get_for(self, user: User) -> dict:
        role = user.role.lower()
        return {
            "role": role, "create_ticket": True, "view_ticket": True,
            "close_ticket": role in {"admin", "it_support"},
            "ticket_scope": "own" if role == "employee" else "all",
        }
