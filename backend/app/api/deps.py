from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.ocr.tesseract_reader import TesseractOcrReader
from app.parsers.factory import build_receipt_parser
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.receipt_repository import ReceiptRepository
from app.repositories.report_repository import ReportRepository
from app.rules.engine import build_default_engine
from app.scoring.risk_scorer import RiskScorer
from app.services.auth_service import AuthService
from app.services.expense_audit_service import ExpenseAuditService
from app.services.report_export_service import ReportExportService
from app.services.report_service import ReportService
from app.summarizers.factory import build_audit_summarizer


def get_employee_repository(db: Session = Depends(get_db)) -> EmployeeRepository:
    return EmployeeRepository(db)


def get_expense_repository(db: Session = Depends(get_db)) -> ExpenseRepository:
    return ExpenseRepository(db)


def get_policy_repository(db: Session = Depends(get_db)) -> PolicyRepository:
    return PolicyRepository(db)


def get_receipt_repository(db: Session = Depends(get_db)) -> ReceiptRepository:
    return ReceiptRepository(db)


def get_audit_flag_repository(db: Session = Depends(get_db)) -> AuditFlagRepository:
    return AuditFlagRepository(db)


def get_audit_log_repository(db: Session = Depends(get_db)) -> AuditLogRepository:
    return AuditLogRepository(db)


def get_report_repository(db: Session = Depends(get_db)) -> ReportRepository:
    return ReportRepository(db)


def get_auth_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
) -> AuthService:
    return AuthService(employee_repo)


def get_report_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    report_repo: ReportRepository = Depends(get_report_repository),
) -> ReportService:
    return ReportService(employee_repo, report_repo)


def get_report_export_service() -> ReportExportService:
    return ReportExportService()


def get_receipt_parser():
    return build_receipt_parser(get_settings())


def get_ocr_reader() -> TesseractOcrReader:
    return TesseractOcrReader(get_settings().tesseract_cmd)


def get_policy_engine():
    return build_default_engine()


def get_risk_scorer() -> RiskScorer:
    return RiskScorer()


def get_audit_summarizer():
    return build_audit_summarizer(get_settings())


def get_expense_audit_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    expense_repo: ExpenseRepository = Depends(get_expense_repository),
    parser=Depends(get_receipt_parser),
    ocr_reader: TesseractOcrReader = Depends(get_ocr_reader),
    engine=Depends(get_policy_engine),
    scorer: RiskScorer = Depends(get_risk_scorer),
    summarizer=Depends(get_audit_summarizer),
    policy_repo: PolicyRepository = Depends(get_policy_repository),
    audit_flag_repo: AuditFlagRepository = Depends(get_audit_flag_repository),
    audit_log_repo: AuditLogRepository = Depends(get_audit_log_repository),
    receipt_repo: ReceiptRepository = Depends(get_receipt_repository),
) -> ExpenseAuditService:
    return ExpenseAuditService(
        session=db,
        employee_repo=employee_repo,
        expense_repo=expense_repo,
        parser=parser,
        ocr_reader=ocr_reader,
        engine=engine,
        scorer=scorer,
        summarizer=summarizer,
        policy_repo=policy_repo,
        audit_flag_repo=audit_flag_repo,
        audit_log_repo=audit_log_repo,
        receipt_repo=receipt_repo,
    )


__all__ = [
    "get_db",
    "get_employee_repository",
    "get_expense_repository",
    "get_auth_service",
    "get_receipt_parser",
    "get_ocr_reader",
    "get_expense_audit_service",
    "get_report_repository",
    "get_report_service",
    "get_report_export_service",
]
