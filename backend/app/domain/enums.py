from enum import StrEnum


class Grade(StrEnum):
    JUNIOR = "JUNIOR"
    SENIOR = "SENIOR"
    MANAGER = "MANAGER"


class Category(StrEnum):
    CAB_FUEL = "CAB_FUEL"
    FOOD = "FOOD"
    CLIENT_MEAL = "CLIENT_MEAL"
    TRAINING = "TRAINING"
    BUSINESS = "BUSINESS"
    MISC = "MISC"


CATEGORY_VALUES = tuple(item.value for item in Category)
CATEGORY_SQL_LIST = ", ".join(f"'{value}'" for value in CATEGORY_VALUES)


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
