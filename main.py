from fastapi import FastAPI, Depends
from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Database config
SQLALCHEMY_DATABASE_URL = "sqlite:///./emails.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# Database model
class EmailRecord(Base):
    __tablename__ = "emails"
    id = Column(Integer, primary_key=True, index=True)
    received_time = Column(DateTime, nullable=False)
    forwarded_time = Column(DateTime, nullable=True)
    subject = Column(String, nullable=False)
    from_email = Column(String, nullable=False)
    to_email = Column(String, nullable=True)

Base.metadata.create_all(bind=engine)

# Pydantic schemas for validation
class EmailCreate(BaseModel):
    received_time: datetime
    forwarded_time: Optional[datetime] = None
    subject: str
    from_email: EmailStr
    to_email: Optional[EmailStr] = None

class EmailOut(BaseModel):
    id: int
    received_time: datetime
    forwarded_time: Optional[datetime]
    subject: str
    from_email: EmailStr
    to_email: Optional[EmailStr]

    class Config:
        orm_mode = True

# FastAPI app instance
app = FastAPI()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# API endpoint to create email record
@app.post("/emails/", response_model=EmailOut)
def create_email(email: EmailCreate, db=Depends(get_db)):
    db_email = EmailRecord(**email.dict())
    db.add(db_email)
    db.commit()
    db.refresh(db_email)
    return db_email

# API endpoint to get all emails
@app.get("/emails/", response_model=list[EmailOut])
def get_emails(db=Depends(get_db)):
    return db.query(EmailRecord).all()
