import subprocess

from pathlib import Path

from app.devices.model import Device



class PsExecClient:
    """
    PsExec远程执行客户端
    """


    def __init__(self):

        # NexusDeploy项目根目录
        self.base_dir = Path(__file__).resolve().parents[2]


        self.psexec_path = (
            self.base_dir
            /
            "tools"
            /
            "PsExec64.exe"
        )



    def check(self):
        """
        检查PsExec是否存在
        """

        if not self.psexec_path.exists():

            raise FileNotFoundError(
                f"找不到PsExec: {self.psexec_path}"
            )


        return True




    def execute(
            self,
            ip,
            username,
            password,
            command,
            wait=False
    ):
        """
        执行远程命令

        wait=True:
            等待程序结束
            适合 hostname、whoami、命令检测


        wait=False:
            异步启动
            适合安装程序、GUI软件
        """


        print(
            "进入 PsExecClient.execute()",
            flush=True
        )


        print(
            "检查 PsExec 文件",
            flush=True
        )


        self.check()


        print(
            "PsExec 文件检查通过",
            flush=True
        )



        cmd = [

            str(self.psexec_path),

            f"\\\\{ip}",

            "-u",
            username,

            "-p",
            password,

            "-h",

            "-i",
            "1"
            #Device.session_id

            

        ]



        #
        # 异步执行
        # 安装程序使用
        #

        if not wait:

            cmd.append("-d")



        cmd.extend(

            [

                "cmd",

                "/c",

                "start",
                "",

                command

            ]

        )

        


        try:


            print(
                "准备执行:",
                flush=True
            )


            print(
                " ".join(cmd),
                flush=True
            )



            process = subprocess.Popen(

                cmd,

                stdout=subprocess.PIPE,

                stderr=subprocess.PIPE,

                text=True,

                creationflags=subprocess.CREATE_NO_WINDOW

            )



            #
            # 不等待
            # GUI安装程序走这里
            #

            if not wait:


                return {

                    "success": True,

                    "message":
                        "远程程序已启动",

                    "command":
                        " ".join(cmd)

                }




            #
            # 等待执行结束
            # hostname检测使用
            #

            try:


                stdout, stderr = process.communicate(

                    timeout=300

                )


            except subprocess.TimeoutExpired:


                process.kill()


                stdout, stderr = process.communicate()



                return {

                    "success": False,

                    "error":
                        "PsExec执行超时"

                }




            return {


                "success":
                    process.returncode == 0,


                "returncode":
                    process.returncode,


                "stdout":
                    stdout,


                "stderr":
                    stderr,


                "command":
                    " ".join(cmd)

            }



        except Exception as e:


            return {


                "success": False,


                "message":
                    str(e)

            }