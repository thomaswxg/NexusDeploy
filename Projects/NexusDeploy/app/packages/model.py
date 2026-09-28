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
    # 安装策略
    #
    # auto:
    # 自动判断
    #
    # silent:
    # 静默安装
    #
    # gui:
    # GUI安装
    #
    # manual:
    # 人工安装
    #
    # script:
    # 脚本安装

    install_strategy = Column(
        String,
        default="auto"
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
    # 等待策略参数
    #
    # process:
    # 等待进程退出
    #
    # manual:
    # 人工确认
    #
    # time:
    # 固定等待

    wait_strategy = Column(
        String,
        default="manual"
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
    verify_file_mode = Column(
        String,
        default="exist",
    )

    verify_type = Column(
        String,
        default="file"
    )
    # 验证策略

    verify_strategy = Column(
        String,
        default="file"
    )

    verify_command = Column(
        Text,
        default=""
    )
      # 驱动验证
    #
    # 示例:
    # worldcup_device.inf
    # xxx.inf
    verify_driver = Column(
        String(500),
        default=""
    )

    log_file = Column(
        String(500),
        default=""
    )