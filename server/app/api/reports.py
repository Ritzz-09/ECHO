from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident, get_owned_report
from app.database.session import get_db
from app.models.report import ReportExport
from app.models.user import User
from app.schemas import ReportCreateRequest, ReportExportResponse
from app.services.audit_service import record_audit_event
from app.services.reports.report_service import generate_and_store_report

router = APIRouter(tags=["Reports"])


@router.post(
    "/incidents/{incident_id}/reports",
    response_model=ReportExportResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_report(
    incident_id: str,
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    export = generate_and_store_report(db, incident_id, payload.report_type, current_user)
    return ReportExportResponse.model_validate(export)


@router.get("/incidents/{incident_id}/reports", response_model=List[ReportExportResponse])
def list_reports(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    exports = (
        db.query(ReportExport)
        .filter(ReportExport.incident_id == incident_id)
        .order_by(desc(ReportExport.generated_at))
        .all()
    )
    return [ReportExportResponse.model_validate(e) for e in exports]


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = get_owned_report(report_id, current_user, db)
    path = Path(report.storage_reference)
    if path.exists():
        content_bytes = path.read_bytes()
    elif getattr(report, "report_payload", None):
        content_bytes = report.report_payload
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated report file is no longer available.",
        )

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=report.incident_id,
        action="REPORT_DOWNLOADED",
        resource_type="REPORT_EXPORT",
        resource_id=report.id,
        details={"filename": report.filename, "report_type": report.report_type},
    )
    db.commit()

    media_type = "application/pdf" if report.report_type == "PDF" else "application/json"
    return Response(
        content=content_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{report.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
