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
            Device.ip_address == "192.168.116.128"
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
            Package.id == 4
        )
        .first()
    )


    if not package:
        print("没有找到软件包")
        exit()



    task = DeploymentTask(

        device_id=device.id,

        package_id=package.id,

        target_path="C:\\Temp\\test.exe",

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