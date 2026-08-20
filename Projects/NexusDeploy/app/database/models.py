from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String


from app.database.db import Base



class DeployProfile(Base):

    __tablename__ = "deploy_profiles"


    id = Column(
        Integer,
        primary_key=True
    )


    name = Column(
        String(100),
        nullable=False
    )


    network = Column(
        String(100)
    )


    username = Column(
        String(100)
    )


    password = Column(
        String(200)
    )


    drive = Column(
        String(10)
    )


    target_path = Column(
        String(200)
    )


    command = Column(
        String(200)
    )