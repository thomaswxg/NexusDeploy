import subprocess
from pathlib import Path


class PsExecClient:
    """
    PsExec远程执行客户端
    """

    def __init__(self):
        # NexusDeploy项目根目录
        self.base_dir = Path(__file__).resolve().parents[2]

        self.psexec_path = (
            self.base_dir
            / "tools"
            / "PsExec64.exe"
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

        ip:
            目标IP

        username:
            管理员账号

        password:
            密码

        command:
            远程命令

        wait:
            True  等待结束
            False 异步执行
        """

        self.check()


        cmd = [
            str(self.psexec_path),

            f"\\\\{ip}",

            "-u",
            username,

            "-p",
            password,

            "-h",
        ]


        # 默认部署模式
        # 不等待安装程序结束
        if not wait:
            cmd.append("-d")


        cmd.extend(
            [
                "cmd",
                "/c",
                command
            ]
        )


        try:

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )


            return {

                "success":
                    result.returncode >= 0,

                "returncode":
                    result.returncode,

                "pid":
                    result.returncode,

                "stdout":
                    result.stdout,

                "stderr":
                    result.stderr,

                "command":
                    " ".join(cmd)

                
            }


        except subprocess.TimeoutExpired:

            return {

                "success": False,

                "error":
                    "PsExec执行超时"

            }


        except Exception as e:

            return {

                "success": False,

                "error":
                    str(e)

            }