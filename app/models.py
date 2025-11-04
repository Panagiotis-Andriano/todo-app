from datetime import datetime, date
from typing import Optional
from sqlmodel import SQLModel, Field

class Task(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field(index=True, min_length=1, max_length=120)

    description: Optional[str] = None

    is_done: bool = Field(default=False)

    created_at: datetime = Field(default_factory=datetime.utcnow)

    due_date: Optional[date] = None

    priority: int = Field(default=2, ge=1, le=3, description="1=Low, 2=Medium, 3=High")