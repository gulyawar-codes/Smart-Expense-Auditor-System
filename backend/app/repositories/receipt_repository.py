from sqlalchemy.orm import Session

from app.models.receipt_upload import ReceiptUpload


class ReceiptRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, receipt: ReceiptUpload) -> ReceiptUpload:
        self.session.add(receipt)
        self.session.flush()
        return receipt

    def get_by_id(self, receipt_id: int) -> ReceiptUpload | None:
        return self.session.get(ReceiptUpload, receipt_id)
