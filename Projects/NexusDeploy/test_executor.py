import os
import unittest

if os.environ.get("NEXUS_RUN_LIVE_TESTS") != "1":
    if __name__ == "__main__":
        print("跳过真实部署测试；如确需运行请设置 NEXUS_RUN_LIVE_TESTS=1")
        raise SystemExit(0)
    raise unittest.SkipTest("真实部署测试默认禁用")

from app.database.db import SessionLocal

from app.devices.model import Device
from app.packages.model import Package
from app.deployment.model import DeploymentTask

from app.deployment.executor import execute_task



db = SessionLocal()


try:

    # 查询设备
    device = (
        db.query(Device)
        .filter(
            Device.ip_address
            == os.environ["NEXUS_TEST_DEVICE_IP"]
        )
        .first()
    )


    if not device:
        print("没有找到设备")
        exit()


    # 查询软件包
    package = (
        db.query(Package)
        .filter(
            Package.id
            == int(
                os.environ.get(
                    "NEXUS_TEST_PACKAGE_ID",
                    "1"
                )
            )
        )
        .first()
    )


    if not package:
        print("没有找到软件包")
        exit()



    task = DeploymentTask(

        device_id=device.id,

        package_id=package.id,

        target_path="C:\\Temp",

        status="pending"

    )


    db.add(task)

    db.commit()

    db.refresh(task)



    print(
        "创建任务:",
        task.id
    )



    result = execute_task(task.id)


    print(
        "执行结果:",
        result
    )


finally:

    db.close()
