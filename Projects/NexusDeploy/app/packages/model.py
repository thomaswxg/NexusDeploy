from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import DateTime

from datetime import datetime

from app.database.db import Base


class Package(Base):

    __tablename__ = "packages"


    id = Column(
        Integer,
        primary_key=True,
        index=True
    )


    # 软件名称
    name = Column(
        String(100),
        nullable=False
    )


    # 软件版本
    version = Column(
        String(50)
    )


    # 文件名称
    file_name = Column(
        String(255)
    )


    # 文件存储路径
    file_path = Column(
        String(500)
    )


    # 文件大小
    file_size = Column(
        Integer
    )


    # 安装命令
    # 示例:
    # 1.exe /silent
    install_command = Column(
        String(500)
    )


    # 创建时间
    created_time = Column(
        DateTime,
        default=datetime.now
    )