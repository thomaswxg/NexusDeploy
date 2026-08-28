import subprocess
import os
from pathlib import Path


# PsExec路径
PSEXEC_PATH = r"tools\PsExec64.exe"


def execute_remote_command(
        ip,
        username,
        password,
        command,
        interactive=False,
        wait=True
):
    """
    远程执行Windows命令

    参数:
        ip:
            目标IP

        username:
            管理员账号

        password:
            密码

        command:
            执行命令

        interactive:
            是否显示目标桌面窗口

        wait:
            是否等待执行完成


    返回:
        {
            success: bool,
            message: str,
            output: str
        }
    """


    try:

        cmd = [
            PSEXEC_PATH,
            rf"\\{ip}",
            "-u",
            username,
            "-p",
            password,
            "-accepteula"
        ]


        # 管理员权限
        cmd.append("-h")


        # GUI交互模式
        if interactive:
            cmd.extend(
                [
                    "-i",
                    "1"
                ]
            )


        # 不等待程序结束
        if not wait:
            cmd.append("-d")


        # 最后追加命令
        cmd.extend(
            [
                "cmd",
                "/c",
                command
            ]
        )


        print("执行PsExec:")
        print(" ".join(cmd))


        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )


        output = (
            result.stdout
            +
            result.stderr
        )


        if result.returncode == 0 or "started on" in output:

            return {
                "success": True,
                "message": "远程执行成功",
                "output": output
            }

        else:

            return {
                "success": False,
                "message": "远程执行失败",
                "output": output
            }


    except subprocess.TimeoutExpired:

        return {
                "success": False,
                "message": "执行超时",
                "output": ""
            }


    except Exception as e:

        return {
            "success": False,
            "message": str(e),
            "output": ""
        }




import subprocess
from pathlib import Path


PSEXEC = r"tools\PsExec64.exe"


def start_remote_program(
        ip,
        username,
        password,
        program_path,
        install_command=""
):
    """
    远程启动程序
    """

    if not Path(PSEXEC).exists():
        return {
            "success": False,
            "message": "PsExec不存在"
        }


    # ==============================
    # 关键修改：
    # 设置程序工作目录
    # ==============================

    program = Path(program_path)

    work_dir = program.parent

    program_name = program.name


    remote_command = (
        f'cd /d "{work_dir}" && '
        f'"{program_name}" {install_command}'
    )


    cmd = [
    PSEXEC,
    fr"\\{ip}",
    "-u",
    username,
    "-p",
    password,
    "-accepteula",
    "-h",
    "-i",
    "1",
    "-d",

    str(program_path)
]

    print("执行PsExec:")
    print(" ".join(cmd))


    try:

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )


        output = result.stdout + result.stderr


        if "started" in output.lower():

            return {
                "success": True,
                "message": "远程程序启动成功",
                "output": output
            }


        return {
            "success": False,
            "message": "启动失败",
            "output": output
        }


    except subprocess.TimeoutExpired:

        return {
            "success": False,
            "message": "PsExec超时"
        }


    except Exception as e:

        return {
            "success": False,
            "message": str(e)
        }




def test_remote_connection(
        ip,
        username,
        password
):
    """
    测试PsExec连接
    """

    return execute_remote_command(
        ip,
        username,
        password,
        "hostname",
        interactive=False,
        wait=True
    )