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

        return False, result.stderr


    return True, "连接成功"





def disconnect_share(ip):


    subprocess.run(

        [
            "net",

            "use",

            f"\\\\{ip}\\C$",

            "/delete"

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

    target_path 示例:

    C:\\Temp\\test.exe

    """


    if not os.path.exists(source_file):

        return False, "源文件不存在"



    # 连接共享

    ok, msg = connect_share(

        ip,

        username,

        password

    )


    if not ok:

        return False, msg



    try:


        # 转换目标路径

        drive_path = target_path.replace(

            ":",

            "$"

        )


        # C:\Temp\a.exe

        # 转换:

        # \\IP\C$\Temp\a.exe


        target = (

            "\\\\"

            + ip

            + "\\"

            + drive_path[0]

            + drive_path[1:]

        )



        target_dir = os.path.dirname(

            target

        )



        if not os.path.exists(target_dir):

            os.makedirs(

                target_dir,

                exist_ok=True

            )



        shutil.copy(

            source_file,

            target

        )


        return True, "文件复制成功"



    except Exception as e:


        return False, str(e)



    finally:


        disconnect_share(ip)