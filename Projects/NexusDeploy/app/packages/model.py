from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Text

from app.database.db import Base


class Package(Base):

    __tablename__ = "packages"


    id = Column(
        Integer,
        primary_key=True
    )


    name = Column(
        String
    )


    version = Column(
        String,
        default=""
    )


    file_name = Column(
        String
    )
    saved_name = Column(
        String
    )

    file_path = Column(
        String
    )


    package_type = Column(
        String,
        default="exe"
    )


    install_type = Column(
        String,
        default=""
    )


    install_command = Column(
        Text,
        default=""
    )


    install_args = Column(
        Text,
        default=""
    )


    require_admin = Column(
        Integer,
        default=1
    )


    post_install_command = Column(
        Text,
        default=""
    )


    wait_time = Column(
        Integer,
        default=300
    )
    # 安装完成等待策略
    #
    # time:
    #     固定等待时间
    #
    # process:
    #     等待安装进程结束
    #
    # manual:
    #     等待人工确认
    #
    # none:
    #     启动即认为完成

    install_wait_type = Column(
        String,
        default="time"
    )


    # 安装过程进程名称
    #
    # 示例:
    # setup.exe
    # msiexec.exe
    # driver.exe

    install_process = Column(
        String,
        default=""
    )

    verify_process = Column(
        String,
        default=""
    )


    verify_file = Column(
        String(500),
        default=""
    )


    verify_type = Column(
        String,
        default="file"
    )


    verify_command = Column(
        Text,
        default=""
    )


    log_file = Column(
        String(500),
        default=""
    )