import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker

load_dotenv()

database_url = URL.create(
  drivername="postgresql+psycopg",
  username=os.getenv("POSTGRES_USER"),
  password=os.getenv("POSTGRES_PASSWORD"),
  host="localhost",
  port=int(os.getenv("POSTGRES_PORT", "5432")),
  database=os.getenv("POSTGRES_DB"),
)

engine = create_engine(database_url)

SessionLocal = sessionmaker(
  bind=engine,
  autoflush=False,
  autocommit=False
)

def get_db():
  db = SessionLocal()
  
  try:
    yield db
  
  finally:
    db.close()

