from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class Task(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field(index=True, min_length=1, max_length=120)

    description: Optional[str] = None

    is_done: bool = Field(default=False)

    created_at: datetime = Field(default_factory=datetime.utcnow)