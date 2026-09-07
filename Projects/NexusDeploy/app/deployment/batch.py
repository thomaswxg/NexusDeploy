from app.database.db import SessionLocal

from app.deployment.model import DeploymentTask


def create_batch_tasks(
        package_id,
        device_ids,
        target_path="C:\\Temp"
):
    """
    批量创建部署任务

    package_id:
        软件包ID

    device_ids:
        设备ID列表

    target_path:
        目标安装目录
    """


    db = SessionLocal()

    tasks = []


    try:

        for device_id in device_ids:


            task = DeploymentTask(

                package_id=package_id,

                device_id=device_id,

                status="pending",

                progress=0,

                target_path=target_path,

                message="等待部署",

                current_step="等待执行"

            )


            db.add(task)

            db.flush()


            tasks.append(task.id)



        db.commit()


        return {
            "success": True,
            "task_ids": tasks,
            "count": len(tasks)
        }



    except Exception as e:


        db.rollback()


        return {
            "success": False,
            "message": str(e)
        }



    finally:

        db.close()