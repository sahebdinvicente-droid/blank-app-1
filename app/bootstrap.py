"""Called at the top of every page: makes sure the DB exists and is seeded."""

from app.db import init_db
from app.seed import seed_if_empty


def bootstrap() -> None:
    init_db()
    seed_if_empty()
