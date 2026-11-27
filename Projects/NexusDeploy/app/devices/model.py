from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import DateTime

from datetime import datetime

from app.database.db import Base
from app.security.credentials import EncryptedString



class Device(Base):


    __tablename__ = "devices"



    id = Column(

        Integer,

        primary_key=True,

        index=True

    )


    hostname = Column(

        String(100),

        nullable=False

    )


    ip_address = Column(

        String(50),

        unique=True,

        nullable=False

    )


    username = Column(

        String(100)

    )


    password = Column(
        EncryptedString()
    )


    drive = Column(

        String(20)

    )


    status = Column(

        String(20),

        default="unknown"

    )


    remark = Column(

        String(200)

    )


    created_time = Column(

        DateTime,

        default=datetime.now

    )
