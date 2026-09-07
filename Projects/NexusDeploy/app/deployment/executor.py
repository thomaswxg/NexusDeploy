import os
import time

from pathlib import Path

from app.database.db import SessionLocal

from app.devices.model import Device
from app.packages.model import Package
from app.deployment.model import DeploymentTask

from app.deployment.smb import copy_file_to_share

from app.deployment.psexec import (
    execute_remote_command,
    start_remote_program
)

from app.deployment.logger import add_log

from app.deployment.service import (
    update_task_progress,
    update_task_status,
)



def copy_file_to_device(
        device,
        package,
        target_path
):

    """
    SMB上传安装包
    """

    source_path = Path(package.file_path)


    if not source_path.is_absolute():

        source_path = (
            Path(__file__)
            .resolve()
            .parents[2]
            /
            source_path
        )


    source = str(source_path)


    if not os.path.exists(source):

        return False, f"软件文件不存在:{source}"


    try:

        return copy_file_to_share(
            device.ip_address,
            device.username,
            device.password,
            source,
            target_path
        )


    except Exception as e:

        return False, str(e)




def get_remote_program(
        package,
        target_path
):

    """
    获取远程真实执行文件路径
    """

    target = Path(target_path)


    # 已经传入exe
    if target.suffix.lower() == ".exe":

        return str(target)


    # 传入目录
    return str(
        target / package.saved_name
    )





def install_remote(
        device,
        package,
        target_path
):

    """
    执行远程安装
    """


    print("开始远程安装")

    print(
        "目标设备:",
        device.ip_address
    )


    exe_path = get_remote_program(
        package,
        target_path
    )


    install_type = (
        package.install_type
        or
        "gui"
    ).lower()


    print(
        "安装模式:",
        install_type
    )


    print(
        "远程程序:",
        exe_path
    )


    #
    # GUI安装
    #

    if install_type == "gui":


        result = start_remote_program(

            device.ip_address,

            device.username,

            device.password,

            exe_path,

            ""

        )


    #
    # 静默安装
    #

    elif install_type == "silent":


        command = (
            f'"{exe_path}" '
            f'{package.install_args or ""}'
        )


        print(
            "静默命令:",
            command
        )


        result = execute_remote_command(

            device.ip_address,

            device.username,

            device.password,

            command,

            wait=False

        )


    #
    # 自定义命令
    #

    elif install_type == "command":


        result = execute_remote_command(

            device.ip_address,

            device.username,

            device.password,

            package.install_command,

            wait=False

        )


    else:


        return False,{
            "message":
            f"未知安装模式:{install_type}"
        }


    return (
        result.get("success"),
        result
    )





def execute_post_install(
        task_id,
        device,
        package
):


    if not package.post_install_command:

        return True,"无后置命令"


    command = package.post_install_command


    add_log(
        task_id,
        "执行后置命令:"+command
    )


    result = execute_remote_command(

        device.ip_address,

        device.username,

        device.password,

        command,

        wait=True

    )


    if result.get("success"):

        return True,"后置命令成功"


    return False,str(result)

def verify_install(
        device,
        package
):

    """
    安装结果验证

    verify_type:
        none
        file
        process
        command
    """


    verify_type = (
        package.verify_type
        or
        "none"
    ).lower()


    print(
        "验证类型:",
        verify_type
    )


    if verify_type == "none":

        return True,"未配置验证"



    elif verify_type == "file":


        if not package.verify_file:

            return False,"未配置验证文件"


        command = (
            f'if exist "{package.verify_file}" '

            'echo EXISTS'
        )



    elif verify_type == "process":


        if not package.verify_process:

            return False,"未配置验证进程"


        command = (

            f'tasklist | findstr '

            f'"{package.verify_process}"'

        )



    elif verify_type == "command":


        if not package.verify_command:

            return False,"未配置验证命令"


        command = package.verify_command



    else:


        return False,f"未知验证类型:{verify_type}"



    print(
        "验证命令:",
        command
    )



    result = execute_remote_command(

        device.ip_address,

        device.username,

        device.password,

        command,

        wait=True

    )



    print(
        "验证结果:",
        result
    )


    output = result.get(
        "output",
        ""
    )



    output = output.upper()



#
# 文件验证
#

    if verify_type == "file":


        if result.get("success"):


            return True,"文件存在，验证成功"



    #
    # 进程验证
    #

    if verify_type == "process":


        if package.verify_process.lower() in output.lower():

            return True,"进程存在"



    #
    # 自定义命令
    #

    if verify_type == "command":


        if result.get("exit_code") == 0:

            return True,"文件存在，验证成功"



    return False,"验证失败，文件不存在"


def wait_install_complete(
        task_id,
        device,
        package
):

    """
    等待安装完成

    manual:
        人工确认

    time:
        固定等待

    process:
        等待安装进程结束
    """


    wait_type = (
        package.install_wait_type
        or
        "time"
    ).lower()


    print(
        "等待类型:",
        wait_type
    )


    #
    # 人工确认
    #
    if wait_type == "manual":


        db = SessionLocal()

        try:

            task = db.query(
                DeploymentTask
            ).filter(
                DeploymentTask.id == task_id
            ).first()


            if task:

                task.status = "waiting"

                task.progress = 70

                task.current_step = (
                    "等待人工确认安装完成"
                )

                task.message = (
                    "等待人工完成安装后调用resume_task继续"
                )

                db.commit()


            return False, "WAITING"


        finally:

            db.close()



    #
    # 固定时间等待
    #
    elif wait_type == "time":


        wait_seconds = (
            package.wait_time
            or
            300
        )


        print(
            "等待秒数:",
            wait_seconds
        )


        time.sleep(
            wait_seconds
        )


        return True, "等待完成"



    #
    # 等待安装进程退出
    #
    elif wait_type == "process":


        if not package.install_process:

            return True, "进程结束"



        command = (
            f'tasklist | findstr '
            f'"{package.install_process}"'
        )


        while True:


            result = execute_remote_command(

                device.ip_address,

                device.username,

                device.password,

                command,

                wait=True

            )


            output = result.get(
                "output",
                ""
            )


            if package.install_process.lower() not in output.lower():

                break


            time.sleep(5)



        return True



    else:


        return True, "默认完成"



def execute_task(task_id):


    db = SessionLocal()


    task=None


    try:


        task = db.query(
            DeploymentTask
        ).filter(
            DeploymentTask.id==task_id
        ).first()



        if not task:

            return False



        add_log(
            task_id,
            "开始执行部署任务"
        )


        device = db.query(
            Device
        ).filter(
            Device.id==task.device_id
        ).first()



        package = db.query(
            Package
        ).filter(
            Package.id==task.package_id
        ).first()



        if not device or not package:


            task.status="failed"

            task.message="设备或软件不存在"

            db.commit()

            return False




        #
        # 上传
        #

        task.status="uploading"

        db.commit()


        success,msg = copy_file_to_device(

            device,

            package,

            task.target_path

        )


        if not success:


            task.status="failed"

            task.message=str(msg)

            db.commit()

            return False



        update_task_progress(

            task_id,

            50,

            "上传完成"

        )



        #
        # 安装
        #

        task.status="installing"

        db.commit()



        success,msg = install_remote(

            device,

            package,

            task.target_path

        )


        print(
            "安装结果:",
            success,
            msg
        )



        if not success:


            task.status="failed"

            task.message=str(msg)

            db.commit()

            return False




        #
        # 等待安装完成
        #

        ok,msg = wait_install_complete(

            task_id,
            device,
            package

        )


        if not ok:


             #
    # 人工等待
    #

            if msg == "WAITING":

                db.commit()

                return True
            



            #
            # 其他错误
            #

            task.status="failed"

            task.message=msg

            db.commit()

            return False



        #
        # 后置
        #

        ok,msg = execute_post_install(

            task_id,

            device,

            package

        )


        if not ok:


            task.status="failed"

            task.message=msg

            db.commit()

            return False




        #
        # 验证
        #

        ok,msg = verify_install(

            device,

            package

        )



        if ok:


            task.status="success"

            task.message=msg


            update_task_progress(

                task_id,

                100,

                "部署完成"

            )


        else:


            task.status="failed"

            task.message=msg



        db.commit()


        return task.status=="success"



    except Exception as e:


        if task:


            task.status="failed"

            task.message=str(e)

            db.commit()


        return False



    finally:


        db.close()