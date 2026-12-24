from enum import StrEnum


class Grade(StrEnum):
    JUNIOR = "JUNIOR"
    SENIOR = "SENIOR"
    MANAGER = "MANAGER"


class Category(StrEnum):
    MEAL = "MEAL"
    TRAVEL = "TRAVEL"
    LODGING = "LODGING"
    SOFTWARE = "SOFTWARE"
    OTHER = "OTHER"


class ClaimStatus(StrEnum):
    SUBMITTED = "SUBMITTED"
    AUTO_APPROVED = "AUTO_APPROVED"
    FLAGGED_FOR_AUDIT = "FLAGGED_FOR_AUDIT"
    MANAGER_APPROVED = "MANAGER_APPROVED"
    REJECTED = "REJECTED"


class Severity(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Role(StrEnum):
    EMPLOYEE = "EMPLOYEE"
    MANAGER = "MANAGER"
