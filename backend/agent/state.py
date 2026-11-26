from typing import Annotated, TypedDict, NotRequired

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session

from models import User


class HelpdeskState(TypedDict):

    messages: Annotated[
        list[BaseMessage],
        add_messages
    ]

    db: Session

    current_user: User

    preferred_intent: NotRequired[str | None]

    last_ticket_no: NotRequired[str | None]