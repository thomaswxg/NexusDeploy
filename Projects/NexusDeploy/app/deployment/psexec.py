import subprocess
import os

from pathlib import Path



# ==========================
# PsExec路径
# ==========================

BASE_DIR = Path(__file__).resolve().parents[2]


PSEXEC_PATH = os.path.join(
    BASE_DIR,
    "tools",
    "PsExec64.exe"
)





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
    """


    try:


        cmd = [

            PSEXEC_PATH,

            rf"\\{ip}",

            "-u",
            username,

            "-p",
            password,

            "-accepteula",

            "-h"

        ]


        if interactive:

            cmd.extend(
                [
                    "-i",
                    "1"
                ]
            )


        if not wait:

            cmd.append("-d")



        #
        # 判断是否需要cmd解释
        #

        # 以下命令必须交给 cmd.exe 解析

        shell_keywords = [

            "cmd ",
            "cmd.exe",

            "powershell",

            "&&",
            "||",
            "cd ",
            "if ",
            "for ",
            "echo ",
            "dir ",
            "tasklist",
            "findstr",
            "wmic",
            "reg ",
        ]


        need_shell = any(

            key in command.lower()

            for key in shell_keywords

        )



        if need_shell:

            cmd.extend(
                [
                    "cmd.exe",
                    "/c",
                    command
                ]
            )

        else:


            command = command.strip()


            if command.startswith('"') and command.endswith('"'):

                command = command[1:-1]


            cmd.append(command)


      



        print("执行PsExec:")
        print(" ".join(cmd))


        result = subprocess.run(

            cmd,

            capture_output=True,

            text=True,

            timeout=120,

            creationflags=subprocess.CREATE_NO_WINDOW

        )


        output = (

            result.stdout

            +

            result.stderr

        )


        print("================")
        print(output)
        print("================")



        if (

            result.returncode == 0

            or

            "started on" in output.lower()

        ):


            return {

                "success": True,

                "message": "远程执行成功",

                "output": output,

                "exit_code":0

            }



        return {

            "success":False,

            "message":"远程执行失败",

            "output":output,

            "exit_code":result.returncode

        }



    except Exception as e:


        return {

             "success":False,

            "exit_code":-1,

            "message":str(e),

            "output":""

        }







def start_remote_program(
        ip,
        username,
        password,
        program_path,
        install_command=""
):

    """
    启动GUI程序

    注意：
    不再经过cmd /c
    直接执行exe
    """


    try:


        program = str(program_path)



        cmd = [

            PSEXEC_PATH,

            rf"\\{ip}",

            "-u",

            username,

            "-p",

            password,

            "-accepteula",

            "-h",

            "-i",

            "1",

            "-d",

            program

        ]



        print("执行PsExec:")

        print(" ".join(cmd))



        print("====== PsExec 参数明细 ======")


        for i,item in enumerate(cmd):

            print(
                i,
                repr(item)
            )


        print("==============================")




        result = subprocess.run(

            cmd,

            capture_output=True,

            text=True,

            timeout=60

        )



        output = (

            result.stdout

            +

            result.stderr

        )


        print("================")

        print(output)

        print("================")




        if (

            "started on" in output.lower()

            or

            "started" in output.lower()

        ):


            return {

                "success":True,

                "message":"GUI程序启动成功",

                "output":output

            }




        return {

            "success":False,

            "message":"GUI程序启动失败",

            "output":output

        }



    except Exception as e:


        return {

            "success":False,

            "message":str(e),

            "output":""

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