from app.database.db import SessionLocal

from app.deployment.model import DeploymentTask
from app.devices.model import Device
from app.packages.model import Package

from app.deployment.executor import (
    execute_post_install,
    verify_install
)

from app.deployment.logger import add_log

from app.deployment.service import update_task_progress



def resume_task(task_id):

    """
    继续人工确认后的任务
    """


    db = SessionLocal()


    try:


        task = db.query(
            DeploymentTask
        ).filter(
            DeploymentTask.id == task_id
        ).first()



        if not task:

            return False



        if task.status != "waiting":

            return False



        device = db.query(
            Device
        ).filter(
            Device.id == task.device_id
        ).first()



        package = db.query(
            Package
        ).filter(
            Package.id == task.package_id
        ).first()



        if not device or not package:

            task.status="failed"

            task.message="设备或软件不存在"

            db.commit()

            return False




        print("继续执行任务:",task_id)



        task.status="verifying"

        task.current_step="开始验证安装"

        db.commit()



        add_log(
            task_id,
            "人工确认完成，继续验证"
        )



        #
        # 后置命令
        #

        #
# 后置命令
#

        if package.post_install_command:


            success,msg = execute_post_install(
                task_id,
                device,
                package
            )


            if not success:


                task.status="failed"

                task.message=msg

                db.commit()

                return False




        #
        # 验证
        #

        success,msg = verify_install(

            device,

            package

        )



        if success:


            task.status="success"

            task.progress=100

            task.current_step="部署完成"

            task.message=msg



            add_log(
                task_id,
                "安装验证成功",
                "SUCCESS"
            )



        else:


            task.status="failed"

            task.message=msg



        db.commit()


        return success



    except Exception as e:


        task.status="failed"

        task.message=str(e)

        db.commit()


        return False



    finally:

        db.close()