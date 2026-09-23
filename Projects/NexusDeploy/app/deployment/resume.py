from app.database.db import SessionLocal

from app.deployment.model import DeploymentTask
from app.devices.model import Device
from app.packages.model import Package

from app.deployment.executor import (
    execute_post_install,
    verify_install,
    validate_package_config,
    load_install_baseline
)

from app.deployment.logger import add_log


def resume_task(
        task_id,
        result="success"
):
    """
    人工确认后的继续执行

    result:
        success = 安装成功
        failed  = 安装失败
        cancel  = 取消安装
    """

    db = SessionLocal()

    task = None

    try:

        # ==================================================
        # 1. 查询任务
        # ==================================================

        task = db.query(
            DeploymentTask
        ).filter(
            DeploymentTask.id == task_id
        ).first()

        if not task:

            print(
                "任务不存在:",
                task_id
            )

            return False


        # ==================================================
        # 2. 只能恢复 waiting_user 状态的任务
        # ==================================================

        if task.status != "waiting_user":

            print(
                "当前状态不能恢复:",
                task.status
            )

            return False


        # ==================================================
        # 3. 检查人工确认结果
        # ==================================================

        if result == "failed":

            task.status = "failed"

            task.progress = 0

            task.current_step = "人工确认安装失败"

            task.message = "用户确认安装失败"

            db.commit()

            add_log(
                task_id,
                "人工确认安装失败",
                "ERROR"
            )

            return False


        if result == "cancel":

            task.status = "cancelled"
            task.progress = 0
            task.current_step = "安装已取消"
            task.message = "用户取消安装"

            db.commit()

            add_log(
                task_id,
                "人工取消安装",
                "WARNING",
            )

            return False


        if result != "success":

            print(
                "未知的人工确认结果:",
                result
            )

            return False


        # ==================================================
        # 4. 查询设备
        # ==================================================

        device = db.query(
            Device
        ).filter(
            Device.id == task.device_id
        ).first()


        # ==================================================
        # 5. 查询软件
        # ==================================================

        package = db.query(
            Package
        ).filter(
            Package.id == task.package_id
        ).first()


        if not device or not package:

            task.status = "failed"

            task.progress = 0

            task.current_step = "设备或软件不存在"

            task.message = "设备或软件不存在"

            db.commit()

            return False


        # ==================================================
        # 6. Package 配置重新检查
        # ==================================================

        config_ok, config_msg = validate_package_config(
            package
        )

        print(
            "resume配置检查:",
            config_ok,
            config_msg
        )


        if not config_ok:

            task.status = "failed"

            task.progress = 0

            task.current_step = "配置检查失败"

            task.message = str(config_msg)

            db.commit()

            return False


        # ==================================================
        # 7. waiting_user -> running
        # ==================================================

        print(
            "继续执行任务:",
            task_id
        )


        task.status = "running"

        task.progress = 85

        task.current_step = "开始安装结果验证"

        task.message = "人工确认完成，开始执行安装后处理"

        db.commit()


        add_log(
            task_id,
            "人工确认完成，恢复任务",
            "INFO"
        )


        # ==================================================
        # 8. 执行安装后处理
        # ==================================================

        if package.post_install_command:

            print(
                "执行安装后处理"
            )

            success, msg = execute_post_install(
                task_id,
                device,
                package
            )


            if not success:

                task.status = "failed"

                task.progress = 0

                task.current_step = "安装后处理失败"

                task.message = msg

                db.commit()

                return False


        # ==================================================
        # 9. 读取安装基线
        # ==================================================

        baseline = load_install_baseline(
            task_id
        )


        print(
            "恢复任务使用基线:",
            baseline
        )


        # ==================================================
        # 10. 最终安装验证
        # ==================================================

        task.progress = 90

        task.current_step = "最终安装验证"

        task.message = "正在验证安装结果"

        db.commit()


        success, msg = verify_install(
            device,
            package,
            baseline
        )


        # ==================================================
        # 11. 根据最终验证结果更新任务
        # ==================================================

        if success:

            task.status = "success"

            task.progress = 100

            task.current_step = "部署完成"

            task.message = msg


            add_log(
                task_id,
                "安装验证成功",
                "SUCCESS"
            )


        else:

            task.status = "failed"

            task.progress = 0

            task.current_step = "安装验证失败"

            task.message = msg


            add_log(
                task_id,
                "安装验证失败",
                "ERROR"
            )


        db.commit()

        return success


    except Exception as e:

        print(
            "resume异常:",
            e
        )


        if task is not None:

            task.status = "failed"

            task.progress = 0

            task.current_step = "恢复任务异常"

            task.message = str(e)

            db.commit()


        return False


    finally:

        db.close()