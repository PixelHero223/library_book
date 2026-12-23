from pydantic import BaseModel, ConfigDict, Field


class BookBase(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None


class BookCreate(BookBase):
    pass


class BookUpdate(BookBase):
    pass


class Book(BookBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    author_id: int
    image: str | None = None


class AuthorBase(BaseModel):
    name: str = Field(min_length=1)


class AuthorCreate(AuthorBase):
    pass


class Author(AuthorBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    image: str | None = None
    books: list[Book] = []


class UserBase(BaseModel):
    login: str = Field(min_length=3, max_length=50)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=72)


class User(UserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
