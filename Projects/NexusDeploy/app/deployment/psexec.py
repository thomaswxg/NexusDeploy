from app.deployment.psexec_client import PsExecClient


client = PsExecClient()


def execute_remote_command(
        ip,
        username,
        password,
        command
):
    """
    PsExec远程执行接口

    返回:
        (True, 信息)
        (False, 错误)
    """

    result = client.execute(

        ip=ip,

        username=username,

        password=password,

        command=command,

        wait=False

    )


    if result.get("success"):

        return (
            True,
            result
        )

    else:

        return (
            False,
            result
        )