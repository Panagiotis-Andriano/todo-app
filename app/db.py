import os

from sqlmodel import SQLModel, create_engine, Session

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./todo.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

def init_db() -> None:
    SQLModel.metadata.create_all(engine)

    with engine.connect() as conn:
        cols = [row[1] for row in conn.exec_driver_sql("PRAGMA table_info('task')").fetchall()]
        if "due_date" not in cols:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN due_date DATE")
            conn.commit()

        if "priority" not in cols:
            conn.exec_driver_sql("ALTER TABLE task ADD COLUMN priority INTEGER DEFAULT 2")
            conn.commit()


def get_session():
    session = Session(engine)
    try:
        yield session
    finally:
        session.close()