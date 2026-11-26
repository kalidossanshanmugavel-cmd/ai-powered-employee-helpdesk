from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

load_dotenv()

from agent.graph import run_langgraph_helpdesk_agent
from auth import clear_auth_cookie, create_access_token, get_current_user, set_auth_cookie, user_response, verify_password
from database import Base, SessionLocal, engine, get_db
from models import User
from schemas import ChatRequest, LoginRequest, TicketCreate, TicketUpdate
from seed import seeder
from services import (DashboardService, DocumentService, EmployeeService,
                      PermissionService, TicketService)


ticket_service = TicketService()
employee_service = EmployeeService()
dashboard_service = DashboardService(ticket_service)
document_service = DocumentService()
permission_service = PermissionService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seeder.run(db)
        print("PostgreSQL tables ready and seed data verified.")
    finally:
        db.close()
    yield


app = FastAPI(title="Employee Helpdesk API", version="5.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/")
def root():
    return {"message": "Employee Helpdesk API is running", "database": "PostgreSQL", "agent": "LangGraph Single Agent"}


@app.post("/api/auth/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Invalid email or password")
    set_auth_cookie(response, create_access_token(user))
    return user_response(user)


@app.get("/api/auth/me")
def me(current_user: User = Depends(get_current_user)):
    return user_response(current_user)


@app.post("/api/auth/logout")
def logout(response: Response):
    clear_auth_cookie(response)
    return {"message": "Logged out successfully"}


@app.get("/api/test")
def test():
    return {"message": "Test endpoint is working"}


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return dashboard_service.get_summary(db)


@app.get("/api/departments")
def departments(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return employee_service.list_departments(db)


@app.get("/api/employees")
def employees(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return employee_service.list_employees(db)


@app.get("/api/tickets")
def tickets(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ticket_service.list(db, current_user)


@app.post("/api/tickets")
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ticket_service.create(db, current_user, payload)


@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: int, payload: TicketUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ticket_service.update(db, current_user, ticket_id, payload)


@app.post("/api/tickets/{ticket_no}/close")
def close_ticket(ticket_no: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ticket_service.close(db, current_user, ticket_no)


@app.get("/api/permissions")
def permissions(current_user: User = Depends(get_current_user)):
    return permission_service.get_for(current_user)


@app.get("/api/documents")
def documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return document_service.list(db)


@app.post("/api/chat")
def chat(payload: ChatRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return run_langgraph_helpdesk_agent(message=payload.message,
        preferred_intent=payload.preferred_intent, last_ticket_no=payload.last_ticket_no,
        db=db, current_user=current_user)
