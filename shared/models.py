from pydantic import BaseModel, validator
from enum import Enum
from datetime import datetime, timezone
from uuid import UUID
from pathlib import Path

class EventType(Enum):
    CREATE = 1
    MODIFY = 2
    DELETE = 3
    MOVE = 4
    ATTRIB = 5

class FileEvent(BaseModel):
    id: UUID
    location_id: str
    volume_id: str
    timestamp: datetime
    event_type: EventType
    path: str | Path
    file_name: str
    size_bytes: int | None
    uid: int | None
    gid: int | None
    pid: int | None
    process_name: str | None
    moved_to_path: str | Path | None

    @validator("timestamp", pre=True, always=True)
    def ensure_utc(cls, v):
        if v is None:
            return v
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)
