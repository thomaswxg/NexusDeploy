from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Text

from app.database.db import Base
from app.security.credentials import EncryptedString


class DeployProfile(Base):

    __tablename__ = "deploy_profiles"


    id = Column(
        Integer,
        primary_key=True
    )


    name = Column(
        String
    )


    network = Column(
        String
    )


    username = Column(
        String
    )


    password = Column(
        EncryptedString()
    )


    drive = Column(
        String
    )


    target_path = Column(
        String
    )


    command = Column(
        Text
    )
