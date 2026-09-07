from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Text
from sqlalchemy import DateTime

from datetime import datetime

from app.database.db import Base


class DeploymentTask(Base):

    __tablename__ = "deployment_tasks"


    id = Column(
        Integer,
        primary_key=True
    )


    device_id = Column(
        Integer
    )


    package_id = Column(
        Integer
    )


    target_path = Column(
        String(500),
        default=""
    )


    status = Column(
        String,
        default="pending"
    )


    progress = Column(
        Integer,
        default=0
    )


    current_step = Column(
        String(200),
        default=""
    )


    message = Column(
        Text,
        default=""
    )



class DeploymentLog(Base):

    __tablename__ = "deployment_logs"


    id = Column(
        Integer,
        primary_key=True
    )


    task_id = Column(
        Integer
    )


    level = Column(
        String,
        default="INFO"
    )


    message = Column(
        Text
    )


    created_time = Column(
        DateTime,
        default=datetime.now
    )