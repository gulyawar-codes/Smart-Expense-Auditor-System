from app import models as _models  # noqa: F401
from app.db.base import Base
from app.db.session import engine


def init_db() -> list[str]:
    Base.metadata.create_all(bind=engine)
    return sorted(Base.metadata.tables.keys())


if __name__ == "__main__":
    tables = init_db()
    print("Initialized tables:", ", ".join(tables))
