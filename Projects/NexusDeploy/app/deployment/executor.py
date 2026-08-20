import os

from pathlib import Path


from app.database.db import SessionLocal

from app.devices.model import Device

from app.packages.model import Package

from app.deployment.model import DeploymentTask

from app.deployment.smb import copy_file_to_share

from app.deployment.psexec import execute_remote_command

from app.deployment.logger import add_log



def copy_file_to_device(
        device,
        package,
        target_path
):

    """
    SMB复制软件到目标电脑
    """


    source = package.file_path


    source_path = Path(source)


    # 数据库存储相对路径
    # uploads\packages\xxx.exe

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
    PsExec远程执行安装
    """


    print(
        "开始远程安装"
    )


    print(
        "目标设备:",
        device.ip_address
    )



    #
    # 判断目标路径
    #

    target_file = Path(target_path)



    # 如果输入的是目录
    # 自动拼接软件名称

    if target_file.suffix.lower() != ".exe":


        target_file = (

            target_file
            /
            package.file_name

        )



    command = str(target_file)



    #
    # 添加安装参数
    #

    if package.install_command:


        command = (

            command

            +
            " "

            +
            package.install_command

        )



    print(
        "执行命令:",
        command
    )



    success, output = execute_remote_command(

        device.ip_address,

        device.username,

        device.password,

        command

    )



    return success, output





def execute_task(task_id):

    """
    执行单个部署任务
    """


    db = SessionLocal()



    try:


        #
        # 获取任务
        #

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



        #
        # 获取设备
        #

        device = (

            db.query(Device)

            .filter(

                Device.id == task.device_id

            )

            .first()

        )



        #
        # 获取软件
        #

        package = (

            db.query(Package)

            .filter(

                Package.id == task.package_id

            )

            .first()

        )





        if device is None or package is None:


            task.status = "failed"

            task.message = (
                "设备或软件不存在"
            )


            add_log(

                task_id,

                task.message,

                "ERROR"

            )


            db.commit()


            return False





        #
        # 上传阶段
        #

        task.status = "uploading"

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


            task.status = "failed"

            task.message = str(msg)


            add_log(

                task_id,

                "上传失败: " + str(msg),

                "ERROR"

            )


            db.commit()


            return False




        add_log(

            task_id,

            "软件上传完成"

        )





        #
        # 安装阶段
        #

        task.status = "installing"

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


            task.status = "success"

            task.message = str(msg)


            add_log(

                task_id,

                "部署成功",

                "SUCCESS"

            )



        else:


            task.status = "failed"

            task.message = str(msg)


            add_log(

                task_id,

                "安装失败: " + str(msg),

                "ERROR"

            )




        db.commit()



        return success





    except Exception as e:



        task.status = "failed"

        task.message = str(e)



        add_log(

            task_id,

            "异常: " + str(e),

            "ERROR"

        )



        db.commit()



        return False





    finally:


        db.close()