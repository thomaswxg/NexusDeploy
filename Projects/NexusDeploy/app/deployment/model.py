from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import DateTime

from datetime import datetime

from app.database.db import Base
from sqlalchemy import Text


class DeploymentTask(Base):


    __tablename__ = "deployment_tasks"



    id = Column(

        Integer,

        primary_key=True,

        index=True

    )



    # 软件包ID

    package_id = Column(

        Integer,

        nullable=False

    )



    # 目标设备ID

    device_id = Column(

        Integer,

        nullable=False

    )



    # 当前状态

    # pending
    # uploading
    # installing
    # success
    # failed

    status = Column(

        String(50),

        default="pending"

    )



    # 目标文件路径

    # 示例:
    # C:\Temp\1.exe
    # D:\Install\1.exe

    target_path = Column(

        String(500)

    )



    # 执行结果信息

    message = Column(

        String(1000)

    )



    # 创建时间

    created_time = Column(

        DateTime,

        default=datetime.now

    )



class DeploymentLog(Base):

    __tablename__ = "deployment_logs"


    id = Column(
        Integer,
        primary_key=True,
        index=True
    )


    task_id = Column(
        Integer,
        nullable=False
    )


    level = Column(
        String(20),
        default="INFO"
    )


    message = Column(
        Text
    )


    created_time = Column(
        DateTime,
        default=datetime.now
    )