from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401
from app.db.session import SessionLocal
from app.models.employee import Employee
from app.models.policy_limit import PolicyLimit

SEED_EMPLOYEES: list[dict[str, object]] = [
    {
        "id": 1,
        "name": "System Actor",
        "email": "system@company.com",
        "grade": "MANAGER",
        "department": "SYSTEM",
    },
    {
        "id": 101,
        "name": "Ananya Rao",
        "email": "e101@company.com",
        "grade": "JUNIOR",
        "department": "Engineering",
    },
    {
        "id": 102,
        "name": "Rahul Mehta",
        "email": "e102@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
    },
    {
        "id": 103,
        "name": "Priya Nair",
        "email": "e103@company.com",
        "grade": "SENIOR",
        "department": "Engineering",
    },
    {
        "id": 104,
        "name": "Vikram Shah",
        "email": "e104@company.com",
        "grade": "SENIOR",
        "department": "Finance",
    },
    {
        "id": 201,
        "name": "Meera Kapoor",
        "email": "e201@company.com",
        "grade": "MANAGER",
        "department": "Finance",
    },
    {
        "id": 202,
        "name": "Arjun Iyer",
        "email": "e202@company.com",
        "grade": "MANAGER",
        "department": "Engineering",
    },
]

SEED_POLICY_LIMITS: list[dict[str, object]] = [
    # Caps are per person. No. of people scales the allowed total.
    {"grade": "JUNIOR", "category": "FOOD", "max_amount": Decimal("5000.00"), "allow_weekend": False},
    {"grade": "JUNIOR", "category": "CLIENT_MEAL", "max_amount": Decimal("5000.00"), "allow_weekend": False},
    {"grade": "JUNIOR", "category": "CAB_FUEL", "max_amount": Decimal("3000.00"), "allow_weekend": True},
    {"grade": "JUNIOR", "category": "TRAINING", "max_amount": Decimal("2000.00"), "allow_weekend": True},
    {"grade": "JUNIOR", "category": "BUSINESS", "max_amount": Decimal("4000.00"), "allow_weekend": False},
    {"grade": "JUNIOR", "category": "MISC", "max_amount": Decimal("1500.00"), "allow_weekend": False},
    {"grade": "SENIOR", "category": "FOOD", "max_amount": Decimal("8000.00"), "allow_weekend": False},
    {"grade": "SENIOR", "category": "CLIENT_MEAL", "max_amount": Decimal("8000.00"), "allow_weekend": False},
    {"grade": "SENIOR", "category": "CAB_FUEL", "max_amount": Decimal("6000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "TRAINING", "max_amount": Decimal("4000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "BUSINESS", "max_amount": Decimal("7000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "MISC", "max_amount": Decimal("2500.00"), "allow_weekend": False},
    {"grade": "MANAGER", "category": "FOOD", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "CLIENT_MEAL", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "CAB_FUEL", "max_amount": Decimal("10000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "TRAINING", "max_amount": Decimal("8000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "BUSINESS", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "MISC", "max_amount": Decimal("4000.00"), "allow_weekend": True},
]

RETIRED_CATEGORIES = ("MEAL", "TRAVEL", "LODGING", "SOFTWARE", "OTHER")


def _upsert_employees(session: Session) -> None:
    for row in SEED_EMPLOYEES:
        locked_id = int(row["id"])
        email = str(row["email"]).strip().lower()
        name = str(row["name"])
        grade = str(row["grade"])
        department = str(row["department"])

        existing = session.scalars(
            select(Employee).where(func.lower(Employee.email) == email)
        ).first()

        if existing is not None:
            existing.email = email
            existing.name = name
            existing.grade = grade
            existing.department = department
            continue

        existing_by_id = session.get(Employee, locked_id)
        if existing_by_id is not None:
            raise ValueError(
                f"Employee id {locked_id} is already assigned to "
                f"{existing_by_id.email!r}, expected {email!r}."
            )

        session.add(
            Employee(
                id=locked_id,
                name=name,
                email=email,
                grade=grade,
                department=department,
            )
        )

    session.flush()
    session.execute(
        text(
            "SELECT setval("
            "pg_get_serial_sequence('employees', 'id'), "
            "(SELECT MAX(id) FROM employees)"
            ");"
        )
    )


def _upsert_policy_limits(session: Session) -> None:
    session.execute(
        text(
            "DELETE FROM policy_limits WHERE category IN "
            "('MEAL', 'TRAVEL', 'LODGING', 'SOFTWARE', 'OTHER')"
        )
    )
    for row in SEED_POLICY_LIMITS:
        grade = str(row["grade"])
        category = str(row["category"])
        max_amount = row["max_amount"]
        allow_weekend = bool(row["allow_weekend"])

        existing = session.scalars(
            select(PolicyLimit).where(
                PolicyLimit.grade == grade,
                PolicyLimit.category == category,
            )
        ).first()

        if existing is not None:
            existing.max_amount = max_amount
            existing.allow_weekend = allow_weekend
            continue

        session.add(
            PolicyLimit(
                grade=grade,
                category=category,
                max_amount=max_amount,
                allow_weekend=allow_weekend,
            )
        )

    session.flush()


def seed_database() -> tuple[int, int]:
    session = SessionLocal()
    try:
        _upsert_employees(session)
        _upsert_policy_limits(session)
        employee_count = session.scalar(select(func.count()).select_from(Employee)) or 0
        policy_count = session.scalar(select(func.count()).select_from(PolicyLimit)) or 0
        session.commit()
        return int(employee_count), int(policy_count)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    employees_total, policies_total = seed_database()
    print(f"Seeded employees: {employees_total}, policy_limits: {policies_total}")
