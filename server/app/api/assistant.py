from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.assistant import InvestigationConversation, InvestigationMessage
from app.models.user import User
from app.schemas import (
    AssistantChatRequest,
    AssistantConversationResponse,
    AssistantMessageResponse,
)
from app.services.assistant.assistant_service import (
    ask_investigation_assistant,
    get_or_create_conversation,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Investigation Assistant"])


@router.get("/incidents/{incident_id}/assistant/history", response_model=AssistantConversationResponse)
def get_assistant_history(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    conv = get_or_create_conversation(db, incident_id, current_user.id)
    msgs = (
        db.query(InvestigationMessage)
        .filter(InvestigationMessage.conversation_id == conv.id)
        .order_by(InvestigationMessage.created_at)
        .all()
    )
    return AssistantConversationResponse(
        conversation_id=conv.id,
        incident_id=incident_id,
        messages=[AssistantMessageResponse.model_validate(m) for m in msgs],
    )


@router.post("/incidents/{incident_id}/assistant/chat", response_model=AssistantMessageResponse)
def chat_with_assistant(
    incident_id: str,
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    reply = ask_investigation_assistant(
        db=db,
        incident=incident,
        user=current_user,
        question=payload.question,
        use_llm=payload.use_llm,
    )
    return AssistantMessageResponse.model_validate(reply)


@router.delete("/incidents/{incident_id}/assistant/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_assistant_history(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    conv = (
        db.query(InvestigationConversation)
        .filter(
            InvestigationConversation.incident_id == incident_id,
            InvestigationConversation.user_id == current_user.id,
        )
        .first()
    )
    if conv:
        db.query(InvestigationMessage).filter(InvestigationMessage.conversation_id == conv.id).delete()
        record_audit_event(
            db,
            user_id=current_user.id,
            incident_id=incident_id,
            action="ASSISTANT_HISTORY_CLEARED",
            resource_type="INVESTIGATION_CONVERSATION",
            resource_id=conv.id,
        )
        db.commit()
    return None
