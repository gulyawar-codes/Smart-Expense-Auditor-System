from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.ocr.tesseract_reader import TesseractOcrReader
from app.parsers.factory import build_receipt_parser
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.services.auth_service import AuthService
from app.services.expense_audit_service import ExpenseAuditService


def get_employee_repository(db: Session = Depends(get_db)) -> EmployeeRepository:
    return EmployeeRepository(db)


def get_expense_repository(db: Session = Depends(get_db)) -> ExpenseRepository:
    return ExpenseRepository(db)


def get_auth_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
) -> AuthService:
    return AuthService(employee_repo)


def get_receipt_parser():
    return build_receipt_parser(get_settings())


def get_ocr_reader() -> TesseractOcrReader:
    return TesseractOcrReader(get_settings().tesseract_cmd)


def get_expense_audit_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    expense_repo: ExpenseRepository = Depends(get_expense_repository),
    parser=Depends(get_receipt_parser),
    ocr_reader: TesseractOcrReader = Depends(get_ocr_reader),
) -> ExpenseAuditService:
    return ExpenseAuditService(
        session=db,
        employee_repo=employee_repo,
        expense_repo=expense_repo,
        parser=parser,
        ocr_reader=ocr_reader,
    )


__all__ = [
    "get_db",
    "get_employee_repository",
    "get_expense_repository",
    "get_auth_service",
    "get_receipt_parser",
    "get_ocr_reader",
    "get_expense_audit_service",
]
