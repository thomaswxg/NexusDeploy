import os
import shutil
import subprocess



def connect_share(
        ip,
        username,
        password
):

    """
    连接Windows共享
    """


    # 清理旧连接

    subprocess.run(

        [
            "net",
            "use",
            f"\\\\{ip}\\C$",
            "/delete",
            "/y"
        ],

        capture_output=True,
        text=True

    )



    command = [

        "net",

        "use",

        f"\\\\{ip}\\C$",

        password,

        f"/user:{username}"

    ]



    result = subprocess.run(

        command,

        capture_output=True,

        text=True

    )


    if result.returncode != 0:

        return False,result.stderr


    return True,"连接成功"




def disconnect_share(ip):

    subprocess.run(

        [
            "net",

            "use",

            f"\\\\{ip}\\C$",

            "/delete",

            "/y"

        ],

        capture_output=True

    )





def copy_file_to_share(
        ip,
        username,
        password,
        source_file,
        target_path
):

    """
    SMB复制文件

    target_path:
        C:\\Temp\\test.exe
    """


    if not os.path.exists(source_file):

        return False, "源文件不存在"



    ok, msg = connect_share(

        ip,

        username,

        password

    )


    if not ok:

        return False, msg



    try:

        # C:\Temp\a.exe
        # 转换:
        # \\IP\C$\Temp\a.exe

        drive_path = target_path.replace(
            ":",
            "$",
            1
        )


        target = (
            "\\\\"
            +
            ip
            +
            "\\"
            +
            drive_path[0]
            +
            drive_path[1:]
        )


        target_dir = os.path.dirname(target)


        if not os.path.exists(target_dir):

            os.makedirs(
                target_dir,
                exist_ok=True
            )


        shutil.copy2(

            source_file,

            target

        )


        return True, "文件复制成功"



    except Exception as e:


        return False, str(e)



    finally:


        disconnect_share(ip)