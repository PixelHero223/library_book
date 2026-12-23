import os
import uuid
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from jose import JWTError
from sqlalchemy.orm import Session

from db import crud, models, schemas
from db.database import SessionLocal, engine

STATIC_DIR = Path(__file__).parent / "static"
IMAGES_DIR = STATIC_DIR / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)
MAX_IMAGE_SIZE = 5 * 1024 * 1024

models.Base.metadata.create_all(bind=engine)

with SessionLocal() as session:
    if crud.get_user(session, "admin") is None:
        crud.create_user(session, "admin", os.getenv("ADMIN_PASSWORD", "admin12345"))

app = FastAPI(title="Менеджер бібліотеки книг")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DB = Annotated[Session, Depends(get_db)]


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DB):
    error = HTTPException(
        status_code=401,
        detail="Увійдіть у систему ще раз",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        login = crud.decode_access_token(token).get("sub")
    except JWTError:
        raise error
    user = crud.get_user(db, login) if login else None
    if user is None:
        raise error
    return user


AUTH = [Depends(get_current_user)]


def find_author(author_id: int, db: DB):
    author = crud.get_author(db, author_id)
    if author is None:
        raise HTTPException(status_code=404, detail="Автора не знайдено")
    return author


def find_book(book_id: int, db: DB):
    book = crud.get_book(db, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книгу не знайдено")
    return book


FoundAuthor = Annotated[models.Author, Depends(find_author)]
FoundBook = Annotated[models.Book, Depends(find_book)]


def remove_image(name: str | None):
    if name:
        (IMAGES_DIR / name).unlink(missing_ok=True)


def replace_image(db: Session, obj, file: UploadFile):
    data = file.file.read(MAX_IMAGE_SIZE + 1)
    if len(data) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=413, detail="Картинка більша за 5 МБ")
    # Тип визначаємо за вмістом файлу, а не за його назвою
    if data.startswith(b"\xff\xd8\xff"):
        ext = ".jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = ".png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ext = ".webp"
    else:
        raise HTTPException(status_code=415, detail="Потрібен файл JPG, PNG або WEBP")
    name = uuid.uuid4().hex + ext
    (IMAGES_DIR / name).write_bytes(data)
    old, obj.image = obj.image, name
    crud.save(db, obj)
    remove_image(old)
    return obj


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/token")
def login_for_token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    user = crud.authenticate_user(db, form.username, form.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Неправильний логін або пароль")
    return {"access_token": crud.create_access_token(user.login), "token_type": "bearer"}


@app.get("/users/me", response_model=schemas.User)
def read_me(user: Annotated[models.User, Depends(get_current_user)]):
    return user


@app.post("/users/", response_model=schemas.User, status_code=201, dependencies=AUTH)
def create_user(user: schemas.UserCreate, db: DB):
    if crud.get_user(db, user.login) is not None:
        raise HTTPException(status_code=409, detail="Такий логін уже є")
    return crud.create_user(db, user.login, user.password)


@app.get("/authors/", response_model=list[schemas.Author])
def read_authors(db: DB, skip: int = 0, limit: int = 100):
    return crud.get_authors(db, skip, limit)


@app.get("/authors/{author_id}", response_model=schemas.Author)
def read_author(author: FoundAuthor):
    return author


@app.post("/authors/", response_model=schemas.Author, dependencies=AUTH)
def create_author(author: schemas.AuthorCreate, db: DB):
    if crud.get_author_by_name(db, author.name):
        raise HTTPException(status_code=409, detail="Такий автор уже є")
    return crud.create_author(db, author)


@app.put("/authors/{author_id}/image", response_model=schemas.Author, dependencies=AUTH)
def upload_author_image(author: FoundAuthor, file: UploadFile, db: DB):
    return replace_image(db, author, file)


@app.delete("/authors/{author_id}", status_code=204, dependencies=AUTH)
def delete_author(author: FoundAuthor, db: DB):
    books = list(author.books)
    images = [author.image] + [book.image for book in books]
    for book in books:
        db.delete(book)
    db.delete(author)
    db.commit()
    for image in images:
        remove_image(image)


@app.get("/books/", response_model=list[schemas.Book])
def read_books(db: DB, skip: int = 0, limit: int = 100):
    return crud.get_books(db, skip, limit)


@app.post("/authors/{author_id}/books/", response_model=schemas.Book, dependencies=AUTH)
def create_book(author: FoundAuthor, book: schemas.BookCreate, db: DB):
    return crud.create_author_book(db, book, author.id)


@app.put("/books/{book_id}", response_model=schemas.Book, dependencies=AUTH)
def update_book(db_book: FoundBook, book: schemas.BookUpdate, db: DB):
    return crud.update_book(db, db_book, book)


@app.delete("/books/{book_id}", status_code=204, dependencies=AUTH)
def delete_book(book: FoundBook, db: DB):
    image = book.image
    crud.delete_book(db, book)
    remove_image(image)


@app.put("/books/{book_id}/image", response_model=schemas.Book, dependencies=AUTH)
def upload_book_image(book: FoundBook, file: UploadFile, db: DB):
    return replace_image(db, book, file)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
