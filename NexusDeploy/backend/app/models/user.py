from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String

from app.database.db import Base


class User(Base):

    __tablename__ = "users"


    id = Column(
        Integer,
        primary_key=True,
        index=True
    )


    username = Column(
        String(50),
        unique=True,
        index=True,
        nullable=False
    )


    password_hash = Column(
        String(200),
        nullable=False
    )


    role = Column(
        String(20),
        default="admin"
    )