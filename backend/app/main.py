from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

app = FastAPI(title="Agencio API", version="0.1.0")


@app.get("/health")
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Indica si la API está viva y puede hablar con la base."""
    db.execute(text("select 1"))
    return {"estado": "ok", "base": "ok"}
