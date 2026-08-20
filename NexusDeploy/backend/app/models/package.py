from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import DateTime
from sqlalchemy import Text

from datetime import datetime

from app.database.db import Base



class Package(Base):

    __tablename__ = "packages"



    id = Column(
        Integer,
        primary_key=True,
        index=True
    )


    name = Column(
        String(100),
        nullable=False
    )


    version = Column(
        String(50),
        nullable=False
    )


    vendor = Column(
        String(100)
    )


    system = Column(
        String(50),
        nullable=False
    )


    architecture = Column(
        String(50)
    )


    package_type = Column(
        String(50),
        nullable=False
    )


    file_path = Column(
        String(255)
    )


    file_size = Column(
        Integer
    )


    description = Column(
        Text
    )


    created_time = Column(
        DateTime,
        default=datetime.now
    )