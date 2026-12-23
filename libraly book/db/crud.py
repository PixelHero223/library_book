import os
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import jwt
from sqlalchemy.orm import Session

from . import models, schemas

SECRET_KEY = os.getenv("BOOK_MANAGEMENT_SECRET_KEY", "development-only-change-me")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 30


def save(db: Session, obj):
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def get_author(db: Session, author_id: int):
    return db.get(models.Author, author_id)


def get_author_by_name(db: Session, name: str):
    return db.query(models.Author).filter(models.Author.name == name).first()


def get_authors(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Author).order_by(models.Author.id.desc()).offset(skip).limit(limit).all()


def create_author(db: Session, author: schemas.AuthorCreate):
    return save(db, models.Author(name=author.name))


def get_book(db: Session, book_id: int):
    return db.get(models.Book, book_id)


def get_books(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Book).offset(skip).limit(limit).all()


def create_author_book(db: Session, book: schemas.BookCreate, author_id: int):
    return save(db, models.Book(**book.model_dump(), author_id=author_id))


def update_book(db: Session, db_book: models.Book, book: schemas.BookUpdate):
    for key, value in book.model_dump().items():
        setattr(db_book, key, value)
    return save(db, db_book)


def delete_book(db: Session, db_book: models.Book):
    db.delete(db_book)
    db.commit()


def get_user(db: Session, login: str):
    return db.query(models.User).filter(models.User.login == login).first()


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    data = password.encode()
    # bcrypt приймає не більше 72 байтів
    return len(data) <= 72 and bcrypt.checkpw(data, hashed.encode())


def create_user(db: Session, login: str, password: str):
    return save(db, models.User(login=login, password=get_password_hash(password)))


def authenticate_user(db: Session, login: str, password: str):
    user = get_user(db, login)
    if user is None or not verify_password(password, user.password):
        return None
    return user


def create_access_token(login: str):
    expires = datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    return jwt.encode({"sub": login, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str):
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
