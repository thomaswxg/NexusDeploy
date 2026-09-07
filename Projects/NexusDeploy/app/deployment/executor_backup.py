import os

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



def copy_file_to_device(
        device,
        package,
        target_path
):

    """
    SMB复制软件
    """


    source_path = Path(
        package.file_path
    )


    # 数据库存的是相对路径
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

        return False, (
            f"软件文件不存在: {source}"
        )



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







def install_remote(
        device,
        package,
        target_path
):

    """
    远程启动安装程序
    """


    print("开始远程安装")


    print(
        "目标设备:",
        device.ip_address
    )



    target = Path(target_path)



    # 如果传入目录
    if target.suffix.lower() != ".exe":

        target = (

            target
            /
            package.file_name

        )



    exe_path = str(target)



    #
    # 根据安装类型生成命令
    #

    install_type = (

        package.install_type

        or

        "GUI"

    )



    print(
        "安装模式:",
        install_type
    )



    #
    # GUI安装
    #

    if install_type == "GUI":


        command = exe_path



    #
    # 静默安装
    #

    elif install_type == "SILENT":


        command = exe_path


        if package.install_command:


            command = (

                exe_path

                +

                " "

                +

                package.install_command

            )



    #
    # 自定义命令
    #

    elif install_type == "COMMAND":


        command = package.install_command



    else:


        return False, (

            f"未知安装模式:{install_type}"

        )



    print(
        "远程执行:",
        command
    )



    #
    # GUI不等待
    # 静默等待退出
    #

    if install_type == "GUI":

        wait = False

    else:

        wait = True



    if install_type == "GUI":

        result = start_remote_program(
            device.ip_address,
            device.username,
            device.password,
            exe_path
    )

        success = result["success"]

    else:

        success, result = execute_remote_command(

        device.ip_address,

        device.username,

        device.password,

        command,

        wait=True

    )


    return success, result







def verify_install(
        device,
        package
):

    """
    验证安装结果
    """



    #
    # 没有配置验证
    #

    if not package.verify_process:


        return True, "未配置验证进程"



    print(
        "开始验证安装结果"
    )


    print(
        "验证进程:",
        package.verify_process
    )



    command = (

        "tasklist | findstr "

        +

        package.verify_process

    )



    success, result = execute_remote_command(

        device.ip_address,

        device.username,

        device.password,

        command,

        wait=True

    )



    if not success:


        return False, result



    stdout = result.get(

        "stdout",

        ""

    )



    print(
        "验证返回:",
        stdout
    )



    if package.verify_process.lower() in stdout.lower():


        return True, "进程验证成功"



    return False, "未发现目标进程"









def execute_task(task_id):

    """
    执行部署任务
    """



    db = SessionLocal()



    task = None



    try:


        task = (

            db.query(DeploymentTask)

            .filter(

                DeploymentTask.id == task_id

            )

            .first()

        )



        if task is None:


            return False




        add_log(

            task_id,

            "开始执行部署任务"

        )



        device = (

            db.query(Device)

            .filter(

                Device.id == task.device_id

            )

            .first()

        )



        package = (

            db.query(Package)

            .filter(

                Package.id == task.package_id

            )

            .first()

        )





        if device is None or package is None:


            task.status="failed"

            task.message="设备或软件不存在"

            db.commit()


            return False






        #
        # 上传文件
        #

        task.status="uploading"

        db.commit()



        add_log(

            task_id,

            "开始上传软件文件"

        )



        success, msg = copy_file_to_device(

            device,

            package,

            task.target_path

        )



        if not success:


            task.status="failed"

            task.message=str(msg)


            add_log(

                task_id,

                "上传失败:"+str(msg),

                "ERROR"

            )


            db.commit()


            return False





        add_log(

            task_id,

            "软件上传完成"

        )






        #
        # 远程安装
        #

        task.status="installing"

        db.commit()



        add_log(

            task_id,

            "开始远程安装"

        )




        success, msg = install_remote(

            device,

            package,

            task.target_path

        )






        if success:



            add_log(

                task_id,

                "安装程序启动成功"

            )



            #
            # 安装验证
            #

            verify_success, verify_msg = verify_install(

                device,

                package

            )




            if verify_success:


                task.status="success"

                task.message=str(verify_msg)



                add_log(

                    task_id,

                    "安装验证成功",

                    "SUCCESS"

                )



            else:


                task.status="failed"

                task.message=str(verify_msg)



                add_log(

                    task_id,

                    "安装验证失败:"+str(verify_msg),

                    "ERROR"

                )




        else:


            task.status="failed"

            task.message=str(msg)



            add_log(

                task_id,

                "安装失败:"+str(msg),

                "ERROR"

            )




        db.commit()



        return task.status == "success"





    except Exception as e:



        if task:


            task.status="failed"

            task.message=str(e)

            db.commit()



        add_log(

            task_id,

            "异常:"+str(e),

            "ERROR"

        )



        return False




    finally:


        db.close()