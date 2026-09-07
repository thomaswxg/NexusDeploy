import subprocess
import time


from app.deployment.psexec import execute_remote_command

from app.deployment.smb import (
    connect_share,
    disconnect_share,
)



def check_ping(
        ip_address,
        timeout=2
):
    """
    Ping检测
    """

    start = time.time()


    try:

        result = subprocess.run(
            [
                "ping",
                "-n",
                "1",
                "-w",
                str(timeout * 1000),
                ip_address,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


        return {

            "success": result.returncode == 0,

            "message":
                "Ping成功"
                if result.returncode == 0
                else
                "Ping失败",

            "time":
                round(
                    time.time() - start,
                    3
                )

        }


    except Exception as e:


        return {

            "success": False,

            "message": str(e),

            "time": 0

        }





def check_smb(
        ip,
        username,
        password
):
    """
    SMB连接检测
    """


    start = time.time()


    try:

        ok, msg = connect_share(
            ip,
            username,
            password,
        )


        if ok:


            disconnect_share(ip)


            return {

                "success": True,

                "message":
                    "SMB连接成功",

                "time":
                    round(
                        time.time()-start,
                        3
                    )

            }



        return {

            "success": False,

            "message": msg,

            "time":
                round(
                    time.time()-start,
                    3
                )

        }



    except Exception as e:


        return {

            "success": False,

            "message": str(e),

            "time":0

        }





def check_psexec(ip, username, password):
    """
    PsExec远程执行检测
    """

    start = time.time()

    try:

        result = execute_remote_command(
            ip,
            username,
            password,
            "hostname",
            wait=True,
        )


        if result.get("success"):


            output = result.get(
                "output",
                ""
            )


            hostname = parse_hostname(
                output
            )


            return {

                "success": True,

                "message": "PsExec连接成功",

                "hostname": hostname,

                "detail": result,

                "time": round(
                    time.time() - start,
                    3
                )

            }



        return {

            "success": False,

            "message": result.get(
                "message",
                "PsExec执行失败"
            ),

            "detail": result,

            "time": round(
                time.time() - start,
                3
            )

        }



    except Exception as e:


        return {

            "success": False,

            "message": str(e),

            "time": 0

        }







def check_device(
        ip,
        username,
        password
):
    """
    综合检测设备

    流程:

    Ping
      |
      SMB
      |
      PsExec

    """


    result = {


        "ip": ip,


        "success": False,


        "ping": None,


        "smb": None,


        "psexec": None,


        "message": ""

    }



    #
    # Ping
    #

    ping_result = check_ping(ip)


    result["ping"] = ping_result



    if not ping_result["success"]:


        result["message"] = "Ping失败"


        return result





    #
    # SMB
    #

    smb_result = check_smb(
        ip,
        username,
        password
    )


    result["smb"] = smb_result



    if not smb_result["success"]:


        result["message"] = "SMB失败"


        return result





    #
    # PsExec
    #

    psexec_result = check_psexec(
        ip,
        username,
        password
    )


    result["psexec"] = psexec_result



    if not psexec_result["success"]:


        result["message"] = "PsExec失败"


        return result





    result["success"] = True


    result["message"] = "设备连接正常"


    return result






def parse_hostname(output):
    """
    从PsExec输出提取hostname
    """

    if not output:
        return None


    lines = output.splitlines()


    for line in lines:

        line = line.strip()


        if not line:
            continue


        # PsExec输出:
        # WIN-PJTAS8OR3V1Connecting to 192.168.116.128...

        if "Connecting to" in line:

            hostname = line.split(
                "Connecting to"
            )[0].strip()


            if hostname:

                return hostname



        ignore = [
            "PsExec",
            "Copyright",
            "Sysinternals",
            "Starting",
            "Copying",
            "Connecting with",
            "cmd exited",
        ]


        if any(
            x in line
            for x in ignore
        ):
            continue


        return line


    return None