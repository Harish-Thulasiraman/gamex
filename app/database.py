import os
from sqlalchemy.orm import DeclarativeBase,sessionmaker

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Check your .env file.")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def check_connection():
    with engine.connect() as conn:
        return conn.execute(text("SELECT 1")).scalar() == 1



class Base(DeclarativeBase):
    pass



SessionLocal = sessionmaker(bind=engine)


def get_db():
    with SessionLocal() as db:
        yield db