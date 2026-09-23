import os
import time

from pathlib import Path
from datetime import datetime

from app.database.db import SessionLocal

from app.devices.model import Device
from app.packages.model import Package
from app.deployment.model import DeploymentTask

from app.deployment.smb import copy_file_to_share

from app.deployment.psexec import (
    execute_remote_command,
    execute_remote_powershell,
    execute_remote_program,
    start_remote_program,
)

from app.deployment.logger import add_log

from app.deployment.service import (
    update_task_progress,
)


# ============================================================
# 常量
# ============================================================

AUTO_CHECK_INTERVAL = 5

# 每个部署任务独立的远程工作目录
#
# 最终结构：
#
# C:\Temp\NexusDeploy\task_44
# C:\Temp\NexusDeploy\task_45
# C:\Temp\NexusDeploy\task_46
#
# 每个任务使用自己的安装包，避免互相占用文件。
REMOTE_WORK_ROOT = r"C:\Temp\NexusDeploy"

def validate_package_config(package):
    """
    校验软件包部署配置是否完整、合法。

    这里只负责检查配置，不执行安装，不连接远程设备。
    """

    # =========================
    # 1. 检查安装类型
    # =========================
    install_type = (package.install_type or "").strip().lower()

    allowed_install_types = {
        "gui",
        "silent",
        "command",
    }

    if install_type not in allowed_install_types:
        return (
            False,
            f"未知安装类型: {package.install_type}",
        )

    # command 安装必须配置 install_command
    if install_type == "command":
        if not (package.install_command or "").strip():
            return (
                False,
                "install_type=command，但未配置 install_command",
            )

    # =========================
    # 2. 检查安装等待方式
    # =========================
    wait_type = (package.install_wait_type or "").strip().lower()

    allowed_wait_types = {
        "auto",
        "manual",
        "time",
        "process",
        "none",
    }

    if wait_type not in allowed_wait_types:
        return (
            False,
            f"未知安装等待方式: {package.install_wait_type}",
        )

    # process 等待方式必须配置进程名
    if wait_type == "process":
        if not (package.install_process or "").strip():
            return (
                False,
                "install_wait_type=process，但未配置 install_process",
            )

    # time 等待方式必须配置有效时间
    if wait_type == "time":
        if package.wait_time is None:
            return (
                False,
                "install_wait_type=time，但未配置 wait_time",
            )

        try:
            wait_time = float(package.wait_time)
        except (TypeError, ValueError):
            return (
                False,
                "wait_time 必须是数字",
            )

        if wait_time < 0:
            return (
                False,
                "wait_time 不能小于 0",
            )

    # =========================
    # 3. 检查最终验证类型
    # =========================
    verify_type = (package.verify_type or "").strip().lower()

    allowed_verify_types = {
        "none",
        "file",
        "driver",
        "process",
        "command",
        "multi",
    }

    if verify_type not in allowed_verify_types:
        return (
            False,
            f"未知验证类型: {package.verify_type}",
        )

    # =========================
    # 4. file 验证
    # =========================
    if verify_type == "file":
        if not (package.verify_file or "").strip():
            return (
                False,
                "verify_type=file，但未配置 verify_file",
            )

    # =========================
    # 5. driver 验证
    # =========================
    if verify_type == "driver":
        if not (package.verify_driver or "").strip():
            return (
                False,
                "verify_type=driver，但未配置 verify_driver",
            )

    # =========================
    # 6. process 验证
    # =========================
    if verify_type == "process":
        if not (package.verify_process or "").strip():
            return (
                False,
                "verify_type=process，但未配置 verify_process",
            )

    # =========================
    # 7. command 验证
    # =========================
    if verify_type == "command":
        if not (package.verify_command or "").strip():
            return (
                False,
                "verify_type=command，但未配置 verify_command",
            )

    # =========================
    # 8. multi 多条件验证
    # =========================
    if verify_type == "multi":
        has_file = bool((package.verify_file or "").strip())
        has_driver = bool((package.verify_driver or "").strip())
        has_process = bool((package.verify_process or "").strip())
        has_command = bool((package.verify_command or "").strip())

        if not (
            has_file
            or has_driver
            or has_process
            or has_command
        ):
            return (
                False,
                "verify_type=multi，但没有配置任何验证条件",
            )

    # =========================
    # 9. 所有检查通过
    # =========================
    return (
        True,
        "Package 配置有效",
    )
# ============================================================
# 构造任务独立远程目录
# ============================================================

def get_task_remote_dir(task_id):
    """
    获取当前部署任务的独立远程工作目录。

    例如：
    C:/Temp/NexusDeploy/task_44
    """

    return os.path.join(
        REMOTE_WORK_ROOT,
        f"task_{task_id}",
    )


# ============================================================
# 构造任务独立远程安装包路径
# ============================================================

def get_task_remote_file(task_id, package):
    """
    获取当前任务的远程安装包完整路径。
    """

    task_dir = get_task_remote_dir(task_id)

    return os.path.join(
        task_dir,
        package.saved_name,
    )


# ============================================================
# 创建远程任务目录
# ============================================================

def create_remote_task_dir(device, task_id):
    """
    在目标机器创建任务专属目录。
    """

    task_dir = get_task_remote_dir(task_id)

    # 使用 PowerShell 创建目录。
    #
    # 注意：
    # 这里不要把 Windows 路径写进普通 Python 字符串
    # 的 \N、\T 等转义环境中。
    command = (
        'powershell -NoProfile -ExecutionPolicy Bypass '
        '-Command '
        '"New-Item -ItemType Directory '
        f"-Path '{task_dir}' "
        '-Force | Out-Null"'
    )

    print(
        "创建远程任务目录:",
        task_dir,
    )

    result = execute_remote_command(
        device.ip_address,
        device.username,
        device.password,
        command,
        wait=True,
    )

    print(
        "创建远程目录结果:",
        result,
    )

    if not result.get(
        "transport_success",
        False,
    ):
        return (
            False,
            "创建远程任务目录失败",
        )

    if result.get("exit_code") != 0:
        return (
            False,
            str(result),
        )

    return (
        True,
        task_dir,
    )


# ============================================================
# 文件复制
# ============================================================

def copy_file_to_device(
    device,
    package,
    target_path,
):
    """
    将安装包复制到远程设备。

    target_path 可以是目录：

        C:\\Temp

    也可以是完整目标文件：

        C:\\Temp\\test.exe
    """

    try:
        ip = device.ip_address
        username = device.username
        password = device.password

        source_file = package.file_path

        # ----------------------------------------------------
        # 检查源文件
        # ----------------------------------------------------

        if not source_file:
            return (
                False,
                "安装包源文件路径为空",
            )

        if not os.path.exists(source_file):
            return (
                False,
                f"源文件不存在: {source_file}",
            )

        target_path = str(target_path)

        # ----------------------------------------------------
        # target_path 是目录
        # ----------------------------------------------------

        if (
            target_path.endswith("\\")
            or target_path.endswith("/")
            or not os.path.splitext(
                os.path.basename(target_path)
            )[1]
        ):
            target_file = os.path.join(
                target_path,
                package.saved_name,
            )
        else:
            # target_path 已经是完整文件路径
            target_file = target_path

        print("准备SMB复制:")
        print("  源文件:", source_file)
        print("  目标文件:", target_file)

        ok, message = copy_file_to_share(
            ip,
            username,
            password,
            source_file,
            target_file,
        )

        if not ok:
            return (
                False,
                message,
            )

        return (
            True,
            message,
        )

    except Exception as e:
        return (
            False,
            str(e),
        )


# ============================================================
# 获取远程安装程序
# ============================================================

def get_remote_program(
    package,
    target_path,
):
    """
    获取远程安装程序路径。

    target_path 如果本身是 exe，
    直接使用。

    如果是目录，
    则拼接 package.saved_name。
    """

    target = Path(target_path)

    # --------------------------------------------------------
    # target_path 本身就是 exe
    # --------------------------------------------------------

    if target.suffix.lower() == ".exe":
        return str(target)

    # --------------------------------------------------------
    # target_path 是目录
    # --------------------------------------------------------

    return str(
        target / package.saved_name
    )


# ============================================================
# 获取安装前文件状态
# ============================================================

def get_file_state(
    device,
    verify_file,
):
    """
    获取目标文件安装前状态。

    返回：

    {
        "exists": True/False,
        "size": 文件大小,
        "last_write": 最后修改时间
    }
    """

    if not verify_file:
        return {
            "exists": False,
            "size": None,
            "last_write": None,
        }

    verify_file = str(verify_file)

    escaped_path = verify_file.replace(
        "'",
        "''",
    )

    script = f"""
$path = '{escaped_path}'

if (Test-Path -LiteralPath $path) {{
    $item = Get-Item -LiteralPath $path

    Write-Output "__NEXUS_FILE_EXISTS__:YES"
    Write-Output ("__NEXUS_FILE_SIZE__:" + $item.Length)
    Write-Output ("__NEXUS_FILE_LASTWRITE__:" + $item.LastWriteTimeUtc.ToString("o"))
}}
else {{
    Write-Output "__NEXUS_FILE_EXISTS__:NO"
}}
"""

    result = execute_remote_powershell(
        device.ip_address,
        device.username,
        device.password,
        script,
        wait=True,
    )

    if not result.get(
        "transport_success",
        False,
    ):
        return {
            "exists": False,
            "size": None,
            "last_write": None,
        }

    output = (
        result.get(
            "output",
            "",
        )
        or ""
    )

    state = {
        "exists": False,
        "size": None,
        "last_write": None,
    }

    for line in output.splitlines():

        line = line.strip()

        if line == "__NEXUS_FILE_EXISTS__:YES":

            state["exists"] = True

        elif line == "__NEXUS_FILE_EXISTS__:NO":

            state["exists"] = False

        elif line.startswith(
            "__NEXUS_FILE_SIZE__:"
        ):

            value = line.split(
                ":",
                1,
            )[1]

            try:
                state["size"] = int(value)
            except Exception:
                pass

        elif line.startswith(
            "__NEXUS_FILE_LASTWRITE__:"
        ):

            state["last_write"] = (
                line.split(
                    ":",
                    1,
                )[1]
            )

    print(
        "安装前文件状态:",
        state,
    )

    return state


# ============================================================
# 获取安装前验证状态
# ============================================================

def capture_install_baseline(
    device,
    package,
):
    """
    在安装程序启动之前记录验证基线。
    """

    baseline = {}

    verify_type = (
        package.verify_type
        or "none"
    ).lower()

    if verify_type == "file":

        baseline["file"] = get_file_state(
            device,
            package.verify_file,
        )

    else:

        baseline["file"] = None

    baseline["captured_at"] = (
        datetime.utcnow().isoformat()
    )

    print(
        "安装前基线:",
        baseline,
    )

    return baseline


# ============================================================
# 远程安装
# ============================================================

def install_remote(
    device,
    package,
    target_path,
):
    """
    启动远程安装程序。

    target_path 应该是任务专属的远程安装包完整路径。

    例如：

        C:/Temp/NexusDeploy/task_44/xxx.exe
    """

    print("开始远程安装")

    print(
        "目标设备:",
        device.ip_address,
    )

    exe_path = get_remote_program(
        package,
        target_path,
    )

    install_type = (
        package.install_type
        or "gui"
    ).lower()

    print(
        "安装模式:",
        install_type,
    )

    print(
        "远程程序:",
        exe_path,
    )

    if install_type == "gui":

        install_args = (
            package.install_args
            or ""
        )

        print(
            "GUI安装参数:",
            install_args,
        )

        result = start_remote_program(
            device.ip_address,
            device.username,
            device.password,
            exe_path,
            install_args,
        )

    elif install_type == "silent":

        install_args = (
            package.install_args
            or ""
        )

        print(
            "静默安装参数:",
            install_args,
        )

        result = execute_remote_program(
            device.ip_address,
            device.username,
            device.password,
            exe_path,
            install_args,
            wait=False,
            interactive=False,
        )

    elif install_type == "command":

        command = (
            package.install_command
            or ""
        )

        if not command:

            return (
                False,
                {
                    "success": False,
                    "transport_success": False,
                    "exit_code": -1,
                    "message": "未配置安装命令",
                },
            )

        print(
            "安装命令:",
            command,
        )

        result = execute_remote_command(
            device.ip_address,
            device.username,
            device.password,
            command,
            wait=True,
        )

    else:

        return (
            False,
            {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": f"未知安装模式:{install_type}",
            },
        )

    print(
        "安装执行结果:",
        result,
    )

    if not result.get(
        "transport_success",
        False,
    ):

        return (
            False,
            result,
        )

    if install_type == "command":

        if result.get("exit_code") != 0:

            return (
                False,
                result,
            )

    if install_type == "silent":

        print(
            "静默安装程序已经启动，"
            "等待安装完成检测",
        )

    if install_type == "gui":

        print(
            "GUI安装程序已经启动，"
            "等待安装完成检测",
        )

    return (
        True,
        result,
    )

def execute_post_install(
    task_id,
    device,
    package,
):
    """
    执行安装后的额外命令。
    """

    if not package.post_install_command:

        return (
            True,
            "无后置命令",
        )

    command = package.post_install_command

    add_log(
        task_id,
        "执行后置命令:" + command,
    )

    print(
        "执行安装后置命令:",
        command,
    )

    result = execute_remote_command(
        device.ip_address,
        device.username,
        device.password,
        command,
        wait=True,
    )

    print(
        "后置命令结果:",
        result,
    )

    if not result.get(
        "transport_success",
        False,
    ):

        return (
            False,
            "后置命令远程执行失败",
        )

    if result.get("exit_code") == 0:

        return (
            True,
            "后置命令成功",
        )

    return (
        False,
        str(result),
    )


# ============================================================
# 自动检测文件状态
# ============================================================

def check_file_condition(
    device,
    package,
    baseline=None,
):
    """
    自动检测验证文件。

    如果安装前文件不存在：
        安装后出现 = 成功

    如果安装前文件存在：
        文件大小变化 = 成功
        或最后修改时间变化 = 成功
    """

    if not package.verify_file:

        return (
            False,
            "未配置验证文件",
        )

    verify_file = str(
        package.verify_file
    )

    escaped_path = verify_file.replace(
        "'",
        "''",
    )

    script = f"""
$path = '{escaped_path}'

if (Test-Path -LiteralPath $path) {{
    $item = Get-Item -LiteralPath $path

    Write-Output "__NEXUS_FILE_EXISTS__:YES"
    Write-Output ("__NEXUS_FILE_SIZE__:" + $item.Length)
    Write-Output ("__NEXUS_FILE_LASTWRITE__:" + $item.LastWriteTimeUtc.ToString("o"))
}}
else {{
    Write-Output "__NEXUS_FILE_EXISTS__:NO"
}}
"""

    result = execute_remote_powershell(
        device.ip_address,
        device.username,
        device.password,
        script,
        wait=True,
    )

    print(
        "自动文件检测结果:",
        result,
    )

    if not result.get(
        "transport_success",
        False,
    ):

        return (
            False,
            "远程文件检测执行失败",
        )

    output = (
        result.get(
            "output",
            "",
        )
        or ""
    )

    current = {
        "exists": False,
        "size": None,
        "last_write": None,
    }

    for line in output.splitlines():

        line = line.strip()

        if line == "__NEXUS_FILE_EXISTS__:YES":

            current["exists"] = True

        elif line == "__NEXUS_FILE_EXISTS__:NO":

            current["exists"] = False

        elif line.startswith(
            "__NEXUS_FILE_SIZE__:"
        ):

            try:

                current["size"] = int(
                    line.split(
                        ":",
                        1,
                    )[1]
                )

            except Exception:
                pass

        elif line.startswith(
            "__NEXUS_FILE_LASTWRITE__:"
        ):

            current["last_write"] = (
                line.split(
                    ":",
                    1,
                )[1]
            )

    # --------------------------------------------------------
    # 文件不存在
    # --------------------------------------------------------

    if not current["exists"]:

        return (
            False,
            "安装文件尚未出现",
        )

    # --------------------------------------------------------
    # 没有安装前基线
    # --------------------------------------------------------

    if not baseline:

        return (
            True,
            "检测到安装文件",
        )

    old = (
        baseline.get("file")
        or {}
    )

    # --------------------------------------------------------
    # 原来不存在
    # --------------------------------------------------------

    if not old.get(
        "exists",
        False,
    ):

        return (
            True,
            "检测到新安装文件",
        )

    # --------------------------------------------------------
    # 原来存在，判断大小变化
    # --------------------------------------------------------

    if (
        old.get("size") is not None
        and current.get("size") is not None
        and old.get("size")
        != current.get("size")
    ):

        return (
            True,
            "检测到安装文件发生变化",
        )

    # --------------------------------------------------------
    # 判断最后修改时间
    # --------------------------------------------------------

    old_time = old.get(
        "last_write"
    )

    new_time = current.get(
        "last_write"
    )

    if (
        old_time
        and new_time
        and old_time != new_time
    ):

        return (
            True,
            "检测到安装文件更新时间变化",
        )

    return (
        False,
        "安装文件原本已存在，当前未检测到文件变化",
    )


# ============================================================
# 自动检测安装条件
# ============================================================

def check_install_condition(
    device,
    package,
    baseline=None,
):
    """
    根据 verify_type 自动判断安装是否完成。
    """

    verify_type = (
        package.verify_type
        or "none"
    ).lower()

    print(
        "自动检测类型:",
        verify_type,
    )

    # ========================================================
    # none
    # ========================================================

    if verify_type == "none":

        return (
            False,
            "未配置自动检测条件",
        )

    # ========================================================
    # file
    # ========================================================

    if verify_type == "file":

        return check_file_condition(
            device,
            package,
            baseline,
        )

    
    if verify_type == "driver":
        ok, message = verify_driver_install(
            device,
            package,
        )

        if ok:
            return (
                True,
                message,
            )

        return (
            False,
            message,
        )
    
    if verify_type == "multi":
        ok, message = verify_install(
            device,
            package,
        )

        if ok:
            return (
                True,
                message,
            )

        return (
            False,
            message,
        )    
    # ========================================================
    # process
    # ========================================================

    if verify_type == "process":

        if not package.verify_process:

            return (
                False,
                "未配置验证进程",
            )

        process_name = package.verify_process

        command = (
            f'tasklist /FI '
            f'"IMAGENAME eq {process_name}"'
        )

        result = execute_remote_command(
            device.ip_address,
            device.username,
            device.password,
            command,
            wait=True,
        )

        if not result.get(
            "transport_success",
            False,
        ):

            return (
                False,
                "远程进程检测执行失败",
            )

        output = (
            result.get(
                "output",
                "",
            )
            or ""
        )

        if process_name.lower() in output.lower():

            return (
                True,
                "检测到目标进程",
            )

        return (
            False,
            "目标进程尚未出现",
        )
    # ========================================================
    # driver
    # ========================================================

    if verify_type == "driver":

        ok, message = verify_driver_install(
            device,
            package,
        )

        if ok:
            return (
                True,
                message,
            )

        return (
            False,
            message,
        )
    # ========================================================
    # command
    # ========================================================

    if verify_type == "command":

        if not package.verify_command:

            return (
                False,
                "未配置验证命令",
            )

        result = execute_remote_command(
            device.ip_address,
            device.username,
            device.password,
            package.verify_command,
            wait=True,
        )

        if not result.get(
            "transport_success",
            False,
        ):

            return (
                False,
                "远程验证命令执行失败",
            )

        if result.get("exit_code") == 0:

            return (
                True,
                "自定义验证命令执行成功",
            )

        return (
            False,
            "自定义验证命令尚未通过",
        )

    return (
        False,
        f"未知验证类型:{verify_type}",
    )


# ============================================================
# 等待安装完成
# ============================================================

def wait_install_complete(
    task_id,
    device,
    package,
    baseline=None,
):
    """
    等待安装完成。

    支持：

    manual
    auto
    time
    process
    none

    特别处理：

    silent + auto
        超时直接失败。

    gui + auto
        超时进入人工等待。
    """

    wait_type = (
        package.install_wait_type
        or "time"
    ).lower()

    install_type = (
        package.install_type
        or "gui"
    ).lower()

    print(
        "等待类型:",
        wait_type,
    )

    print(
        "安装模式:",
        install_type,
    )

    # ========================================================
    # manual
    # ========================================================

    if wait_type == "manual":

        db = SessionLocal()

        try:

            task = db.query(
                DeploymentTask
            ).filter(
                DeploymentTask.id == task_id
            ).first()

            if task:

                task.status = "waiting"

                task.progress = 70

                task.current_step = (
                    "等待人工确认安装完成"
                )

                task.message = (
                    "请在目标电脑完成安装，"
                    "完成后调用resume_task继续"
                )

                db.commit()

            return (
                False,
                "WAITING",
            )

        finally:

            db.close()

    # ========================================================
    # auto
    # ========================================================

    if wait_type == "auto":

        wait_seconds = (
            package.wait_time
            or 300
        )

        print(
            "自动检测最大等待时间:",
            wait_seconds,
        )

        # ----------------------------------------------------
        # 没有验证条件
        # ----------------------------------------------------

        if (
            not package.verify_type
            or package.verify_type.lower()
            == "none"
        ):

            # Silent 没有验证条件时，
            # 不能自动判断成功。
            if install_type == "silent":

                return (
                    False,
                    "静默安装未配置自动验证条件",
                )

            db = SessionLocal()

            try:

                task = db.query(
                    DeploymentTask
                ).filter(
                    DeploymentTask.id == task_id
                ).first()

                if task:

                    task.status = "waiting"

                    task.progress = 70

                    task.current_step = (
                        "等待人工确认安装完成"
                    )

                    task.message = (
                        "自动检测未配置验证条件，"
                        "转为人工确认"
                    )

                    db.commit()

                return (
                    False,
                    "WAITING",
                )

            finally:

                db.close()

        # ----------------------------------------------------
        # 自动检测循环
        # ----------------------------------------------------

        elapsed = 0

        while elapsed < wait_seconds:

            print(
                "--------------------------------"
            )

            print(
                "正在自动检测安装状态..."
            )

            print(
                "已经等待:",
                elapsed,
                "秒",
            )

            success, message = (
                check_install_condition(
                    device,
                    package,
                    baseline,
                )
            )

            if success:

                print(
                    "安装完成:",
                    message,
                )

                update_task_progress(
                    task_id,
                    85,
                    "自动检测到安装完成",
                )

                return (
                    True,
                    message,
                )

            print(
                "尚未完成:",
                message,
            )

            elapsed += AUTO_CHECK_INTERVAL

            time.sleep(
                AUTO_CHECK_INTERVAL
            )

        # ====================================================
        # 自动检测超时
        # ====================================================

        # ----------------------------------------------------
        # Silent
        #
        # 静默安装理论上不能要求人工点击。
        #
        # 如果超时：
        #
        # 1. 可能安装程序挂起
        # 2. 可能存在交互式子安装程序
        # 3. 可能驱动安装程序卡住
        # 4. 可能验证条件不正确
        #
        # 这里直接失败，并留下明确原因。
        # ----------------------------------------------------

        if install_type == "silent":

            print(
                "Silent安装自动检测超时，任务失败"
            )

            message = (
                f"静默安装在{wait_seconds}秒内"
                "未检测到安装完成；"
                "可能存在交互式子安装程序、"
                "安装程序挂起或验证条件未满足"
            )

            add_log(
                task_id,
                message,
                "ERROR",
            )

            return (
                False,
                message,
            )

        # ----------------------------------------------------
        # GUI模式超时
        #
        # GUI可能只是安装时间比较长，
        # 因此允许进入人工等待。
        # ----------------------------------------------------

        print(
            "GUI自动检测超时，进入人工等待"
        )

        db = SessionLocal()

        try:

            task = db.query(
                DeploymentTask
            ).filter(
                DeploymentTask.id == task_id
            ).first()

            if task:

                task.status = "waiting"

                task.progress = 80

                task.current_step = (
                    "自动检测超时，等待人工确认"
                )

                task.message = (
                    "自动检测未发现安装完成，"
                    "完成安装后可调用resume_task继续"
                )

                db.commit()

            return (
                False,
                "WAITING",
            )

        finally:

            db.close()

    # ========================================================
    # 固定等待
    # ========================================================

    if wait_type == "time":

        wait_seconds = (
            package.wait_time
            or 300
        )

        print(
            "固定等待秒数:",
            wait_seconds,
        )

        time.sleep(
            wait_seconds
        )

        return (
            True,
            "固定等待完成",
        )

    # ========================================================
    # 等待安装进程结束
    # ========================================================

    if wait_type == "process":

        if not package.install_process:

            return (
                True,
                "未配置安装进程，跳过等待",
            )

        process_name = (
            package.install_process
        )

        command = (
            f'tasklist /FI '
            f'"IMAGENAME eq {process_name}"'
        )

        wait_seconds = (
            package.wait_time
            or 300
        )

        elapsed = 0

        while elapsed < wait_seconds:

            result = execute_remote_command(
                device.ip_address,
                device.username,
                device.password,
                command,
                wait=True,
            )

            if not result.get(
                "transport_success",
                False,
            ):

                return (
                    False,
                    "远程进程检测执行失败",
                )

            output = (
                result.get(
                    "output",
                    "",
                )
                or ""
            )

            if process_name.lower() not in output.lower():

                return (
                    True,
                    "安装进程已结束",
                )

            print(
                "安装进程仍在运行..."
            )

            time.sleep(
                AUTO_CHECK_INTERVAL
            )

            elapsed += AUTO_CHECK_INTERVAL

        return (
            False,
            "安装进程等待超时",
        )

    # ========================================================
    # none
    # ========================================================

    if wait_type == "none":

        return (
            True,
            "无需等待",
        )

    return (
        False,
        f"未知等待类型:{wait_type}",
    )


# ============================================================
# 最终文件验证
# ============================================================

def verify_file_install(
    device,
    package,
):
    """
    最终确认验证文件是否存在。

    注意：

    自动检测是判断“安装过程中是否发生变化”。

    最终验证则只判断：

        目标软件文件是否真正存在。
    """

    if not package.verify_file:

        return (
            False,
            "未配置验证文件",
        )

    verify_file = str(
        package.verify_file
    )

    escaped_path = verify_file.replace(
        "'",
        "''",
    )

    script = f"""
$path = '{escaped_path}'

if (Test-Path -LiteralPath $path) {{
    $item = Get-Item -LiteralPath $path

    Write-Output "__NEXUS_VERIFY_FILE__:YES"
    Write-Output ("__NEXUS_VERIFY_SIZE__:" + $item.Length)
}}
else {{
    Write-Output "__NEXUS_VERIFY_FILE__:NO"
}}
"""

    print(
        "最终文件验证:",
        verify_file,
    )

    result = execute_remote_powershell(
        device.ip_address,
        device.username,
        device.password,
        script,
        wait=True,
    )

    print(
        "文件验证结果:",
        result,
    )

    if not result.get(
        "transport_success",
        False,
    ):

        return (
            False,
            "远程文件验证执行失败",
        )

    output = (
        result.get(
            "output",
            "",
        )
        or ""
    )

    if (
        "__NEXUS_VERIFY_FILE__:YES"
        in output
    ):

        return (
            True,
            "文件存在，验证成功",
        )

    return (
        False,
        "文件不存在，验证失败",
    )


# ============================================================
# 最终安装结果验证
# ============================================================




def verify_driver_install(
    device,
    package,
):
    """
    验证 Windows Driver Store 中是否已经存在指定驱动 INF。

    Package 配置：

        verify_type = "driver"
        verify_driver = "worldcup_device.inf"

    使用远程 PowerShell 执行 pnputil，
    检查 Windows Driver Store 中是否存在指定 INF。
    """

    if not package.verify_driver:

        return (
            False,
            "未配置驱动 INF 名称",
        )

    inf_name = (
        package.verify_driver
        .strip()
    )

    print(
        "验证驱动 INF:",
        inf_name,
    )

    # --------------------------------------------------------
    # 使用 PowerShell 远程执行 pnputil
    # --------------------------------------------------------

    script = r'''
$drivers = pnputil.exe /enum-drivers | Out-String

if ($drivers -match [regex]::Escape("__INF_NAME__")) {
    Write-Output "__NEXUS_DRIVER_FOUND__:YES"
}
else {
    Write-Output "__NEXUS_DRIVER_FOUND__:NO"
}
'''

    script = script.replace(
        "__INF_NAME__",
        inf_name
    )

    result = execute_remote_powershell(
        device.ip_address,
        device.username,
        device.password,
        script,
        wait=True,
    )

    # --------------------------------------------------------
    # 远程执行失败
    # --------------------------------------------------------

    if not result.get(
        "transport_success",
        False,
    ):

        return (
            False,
            "远程驱动验证执行失败",
        )

    output = (
        result.get(
            "output",
            "",
        )
        or ""
    )

    output_upper = output.upper()

    # --------------------------------------------------------
    # 驱动存在
    # --------------------------------------------------------

    if "__NEXUS_DRIVER_FOUND__:YES" in output_upper:

        return (
            True,
            f"驱动包已安装: {inf_name}",
        )

    # --------------------------------------------------------
    # 驱动不存在
    # --------------------------------------------------------

    if "__NEXUS_DRIVER_FOUND__:NO" in output_upper:

        return (
            False,
            f"驱动包未安装: {inf_name}",
        )

    # --------------------------------------------------------
    # 没有得到有效验证标记
    # --------------------------------------------------------

    return (
        False,
        "驱动验证未返回有效结果",
    )

# ============================================================
# 最终安装结果统一验证
# ============================================================

def verify_install(
    device,
    package,
):
    """
    根据 verify_type 执行最终安装结果验证。

    支持：

        none
        file
        driver
        process
        command
        multi

    multi 模式：
        配置哪些验证条件，就执行哪些条件。
        所有已配置条件必须全部成功。
    """

    verify_type = (
        package.verify_type
        or "none"
    ).lower().strip()

    print(
        "最终验证类型:",
        verify_type,
    )

    # --------------------------------------------------------
    # none
    # --------------------------------------------------------

    if verify_type == "none":
        return (
            True,
            "未配置验证",
        )

    # --------------------------------------------------------
    # file
    # --------------------------------------------------------

    if verify_type == "file":
        return verify_file_install(
            device,
            package,
        )

    # --------------------------------------------------------
    # driver
    # --------------------------------------------------------

    if verify_type == "driver":
        return verify_driver_install(
            device,
            package,
        )

    # --------------------------------------------------------
    # process
    # --------------------------------------------------------

    if verify_type == "process":

        if not package.verify_process:
            return (
                False,
                "未配置验证进程",
            )

        process_name = (
            package.verify_process.strip()
        )

        command = (
            f'tasklist /FI '
            f'"IMAGENAME eq {process_name}"'
        )

        result = execute_remote_command(
            device.ip_address,
            device.username,
            device.password,
            command,
            wait=True,
        )

        if not result.get(
            "transport_success",
            False,
        ):
            return (
                False,
                "远程进程验证执行失败",
            )

        output = (
            result.get(
                "output",
                "",
            )
            or ""
        )

        if process_name.lower() in output.lower():
            return (
                True,
                "进程存在，验证成功",
            )

        return (
            False,
            "进程不存在，验证失败",
        )

    # --------------------------------------------------------
    # command
    # --------------------------------------------------------

    if verify_type == "command":

        if not package.verify_command:
            return (
                False,
                "未配置验证命令",
            )

        result = execute_remote_command(
            device.ip_address,
            device.username,
            device.password,
            package.verify_command,
            wait=True,
        )

        if not result.get(
            "transport_success",
            False,
        ):
            return (
                False,
                "远程验证命令执行失败",
            )

        if result.get("exit_code") == 0:
            return (
                True,
                "自定义验证命令执行成功",
            )

        return (
            False,
            "自定义验证命令执行失败",
        )

    # ========================================================
    # multi
    # ========================================================

    if verify_type == "multi":

        results = []

        print("开始执行多条件验证")

        # ----------------------------------------------------
        # 1. 文件验证
        # ----------------------------------------------------

        if package.verify_file:

            print(
                "执行文件验证:",
                package.verify_file,
            )

            ok, message = verify_file_install(
                device,
                package,
            )

            results.append(
                (
                    "file",
                    ok,
                    message,
                )
            )

        # ----------------------------------------------------
        # 2. 驱动验证
        # ----------------------------------------------------

        if package.verify_driver:

            print(
                "执行驱动验证:",
                package.verify_driver,
            )

            ok, message = verify_driver_install(
                device,
                package,
            )

            results.append(
                (
                    "driver",
                    ok,
                    message,
                )
            )

        # ----------------------------------------------------
        # 3. 进程验证
        # ----------------------------------------------------

        if package.verify_process:

            print(
                "执行进程验证:",
                package.verify_process,
            )

            process_name = (
                package.verify_process.strip()
            )

            command = (
                f'tasklist /FI '
                f'"IMAGENAME eq {process_name}"'
            )

            result = execute_remote_command(
                device.ip_address,
                device.username,
                device.password,
                command,
                wait=True,
            )

            if not result.get(
                "transport_success",
                False,
            ):
                ok = False
                message = (
                    "远程进程验证执行失败"
                )
            else:

                output = (
                    result.get(
                        "output",
                        "",
                    )
                    or ""
                )

                if (
                    process_name.lower()
                    in output.lower()
                ):
                    ok = True
                    message = (
                        "进程存在，验证成功"
                    )
                else:
                    ok = False
                    message = (
                        "进程不存在，验证失败"
                    )

            results.append(
                (
                    "process",
                    ok,
                    message,
                )
            )

        # ----------------------------------------------------
        # 4. 自定义命令验证
        # ----------------------------------------------------

        if package.verify_command:

            print(
                "执行命令验证:",
                package.verify_command,
            )

            result = execute_remote_command(
                device.ip_address,
                device.username,
                device.password,
                package.verify_command,
                wait=True,
            )

            if not result.get(
                "transport_success",
                False,
            ):
                ok = False
                message = (
                    "远程验证命令执行失败"
                )

            elif result.get(
                "exit_code"
            ) == 0:

                ok = True
                message = (
                    "自定义验证命令执行成功"
                )

            else:

                ok = False
                message = (
                    "自定义验证命令执行失败"
                )

            results.append(
                (
                    "command",
                    ok,
                    message,
                )
            )

        # ----------------------------------------------------
        # 没有配置任何验证条件
        # ----------------------------------------------------

        if not results:

            return (
                False,
                "multi 未配置任何验证条件",
            )

        # ----------------------------------------------------
        # 汇总验证结果
        # ----------------------------------------------------

        failed = []

        success = []

        for verify_name, ok, message in results:

            print(
                f"验证结果 [{verify_name}]:",
                ok,
                message,
            )

            if ok:
                success.append(
                    f"{verify_name}: {message}"
                )
            else:
                failed.append(
                    f"{verify_name}: {message}"
                )

        # ----------------------------------------------------
        # 所有条件成功
        # ----------------------------------------------------

        if not failed:

            return (
                True,
                "多条件验证全部成功；"
                + "；".join(success),
            )

        # ----------------------------------------------------
        # 至少一个条件失败
        # ----------------------------------------------------

        return (
            False,
            "多条件验证失败；"
            + "；".join(failed),
        )

    # --------------------------------------------------------
    # 未知验证类型
    # --------------------------------------------------------

    return (
        False,
        f"未知验证类型: {verify_type}",
    )
# ============================================================
# 主执行流程
# ============================================================

def resume_task(task_id):
    """
    恢复处于 waiting 状态的任务。

    GUI 安装完成后调用：
        resume_task(task_id)

    流程：
    waiting -> running -> 安装后处理 -> 最终验证
    成功：success / 100
    失败：failed
    """
    db = SessionLocal()

    try:
        task = db.query(DeploymentTask).filter(
            DeploymentTask.id == task_id
        ).first()

        if not task:
            print(f"任务不存在: {task_id}")
            return False

        if task.status != "waiting":
            print(
                f"任务 {task_id} 当前状态为 {task.status}，"
                "只有 waiting 状态才能 resume"
            )
            return False

        device = db.query(Device).filter(
            Device.id == task.device_id
        ).first()

        package = db.query(Package).filter(
            Package.id == task.package_id
        ).first()

        # ============================================================
        # 1. 检查目标设备
        # ============================================================
        if not device:
            task.status = "failed"
            task.progress = 0
            task.current_step = "任务恢复失败"
            task.message = "任务恢复失败：目标设备不存在"

            db.commit()

            print(f"任务 {task_id} 恢复失败：目标设备不存在")
            return False

        # ============================================================
        # 2. 检查安装包
        # ============================================================
        if not package:
            task.status = "failed"
            task.progress = 0
            task.current_step = "任务恢复失败"
            task.message = "任务恢复失败：安装包不存在"

            db.commit()

            print(f"任务 {task_id} 恢复失败：安装包不存在")
            return False
                # ============================================================
        # 3. 检查 Package 部署配置
        #
        # resume_task() 同样必须进行配置校验。
        # 防止任务进入 waiting 后，Package 配置已经被修改，
        # 恢复任务时继续使用错误配置。
        # ============================================================

        config_ok, config_message = validate_package_config(
            package
        )

        print(
            "Package配置校验:",
            config_ok,
            config_message,
        )

        if not config_ok:
            task.status = "failed"
            task.progress = 0
            task.current_step = "配置校验失败"
            task.message = str(config_message)

            db.commit()

            add_log(
                task_id,
                "Package配置校验失败:"
                + str(config_message),
                "ERROR",
            )

            print(
                f"任务 {task_id} 恢复失败："
                f"Package配置无效：{config_message}"
            )

            return False
        
        host = device.ip_address
        
        print("=" * 70)
        print(f"恢复等待任务: {task_id}")
        print(f"目标设备: {host}")
        print(f"安装包: {package.saved_name}")
        print("=" * 70)

        # ============================================================
        # 3. waiting -> running
        # ============================================================
        task.status = "running"
        task.progress = 85
        task.current_step = "恢复任务并验证安装结果"
        task.message = "人工确认安装完成，开始执行安装后处理和最终验证"

        db.commit()

        # ============================================================
        # 4. 执行安装后处理
        #
        # execute_task() 在 waiting 时提前返回，
        # 因此 post_install_command 尚未执行。
        # 这里补执行一次。
        # ============================================================
        post_ok, post_msg = execute_post_install(
            task_id,
            device,
            package,
        )

        if not post_ok:
            task.status = "failed"
            task.progress = 0
            task.current_step = "安装后处理失败"
            task.message = f"安装后处理失败: {post_msg}"

            db.commit()

            print(f"任务 {task_id} 恢复失败：安装后处理失败")
            return False

        # ============================================================
        # 5. 安装后处理成功
        # ============================================================
        task.status = "running"
        task.progress = 90
        task.current_step = "最终验证"
        task.message = "安装后处理完成，正在执行最终安装验证"

        db.commit()

        # ============================================================
        # 6. 最终验证
        # ============================================================
        verify_ok, verify_msg = verify_install(
            device,
            package,
        )

        # ============================================================
        # 7. 验证成功
        # ============================================================
        if verify_ok:
            task.status = "success"
            task.progress = 100
            task.current_step = "部署完成"
            task.message = verify_msg

            db.commit()

            print(f"任务 {task_id} 恢复成功")
            return True

        # ============================================================
        # 8. 验证失败
        # ============================================================
        task.status = "failed"
        task.progress = 0
        task.current_step = "安装验证失败"
        task.message = f"最终验证失败: {verify_msg}"

        db.commit()

        print(f"任务 {task_id} 恢复失败：最终验证失败")
        return False

    except Exception as e:
        print(f"恢复任务 {task_id} 异常: {e}")

        try:
            task = db.query(DeploymentTask).filter(
                DeploymentTask.id == task_id
            ).first()

            if task:
                task.status = "failed"
                task.progress = 0
                task.current_step = "任务恢复异常"
                task.message = f"恢复任务异常: {e}"

                db.commit()

        except Exception:
            db.rollback()

        return False

    finally:
        db.close()


def execute_task(task_id):

    db = SessionLocal()

    task = None

    try:

        # ====================================================
        # 获取任务
        # ====================================================

        task = db.query(
            DeploymentTask
        ).filter(
            DeploymentTask.id == task_id
        ).first()

        if not task:

            print(
                "任务不存在:",
                task_id,
            )

            return False

        add_log(
            task_id,
            "开始执行部署任务",
        )

        # ====================================================
        # 获取设备
        # ====================================================

        device = db.query(
            Device
        ).filter(
            Device.id == task.device_id
        ).first()

        # ====================================================
        # 获取软件
        # ====================================================

        package = db.query(
            Package
        ).filter(
            Package.id == task.package_id
        ).first()

        if not device or not package:

            task.status = "failed"

            task.message = (
                "设备或软件不存在"
            )

            db.commit()

            return False
        
        # ====================================================
        # 部署配置校验
        #
        # 在上传安装包之前检查 Package 配置
        # 配置错误时直接终止任务
        # ====================================================

        config_ok, config_message = validate_package_config(
            package
        )

        print(
            "Package配置校验:",
            config_ok,
            config_message,
        )

        if not config_ok:

            task.status = "failed"

            task.progress = 0

            task.current_step = (
                "配置校验失败"
            )

            task.message = str(
                config_message
            )

            db.commit()

            add_log(
                task_id,
                "Package配置校验失败:"
                + str(config_message),
                "ERROR",
            )

            return False
        # ====================================================
        # 获取任务专属远程目录
        # ====================================================

        task_remote_dir = get_task_remote_dir(
            task_id
        )

        task_remote_file = get_task_remote_file(
            task_id,
            package
        )

        print(
            "任务远程目录:",
            task_remote_dir,
        )

        print(
            "任务远程安装包:",
            task_remote_file,
        )

        add_log(
            task_id,
            f"任务远程目录:{task_remote_dir}",
        )

        add_log(
            task_id,
            f"任务远程安装包:{task_remote_file}",
        )

        # ====================================================
        # 安装前基线
        #
        # 必须在安装程序启动之前获取
        # ====================================================

        print(
            "获取安装前验证基线..."
        )

        baseline = capture_install_baseline(
            device,
            package
        )

        # ====================================================
        # 创建远程任务目录
        # ====================================================

        task.status = "uploading"

        task.current_step = (
            "创建远程任务目录"
        )

        task.progress = 5

        task.message = (
            "正在创建远程任务目录"
        )

        db.commit()

        ok, result = create_remote_task_dir(
            device,
            task_id
        )

        if not ok:

            task.status = "failed"

            task.message = str(
                result
            )

            task.current_step = (
                "创建远程任务目录失败"
            )

            db.commit()

            add_log(
                task_id,
                "创建远程任务目录失败:"
                + str(result),
                "ERROR",
            )

            return False

        # ====================================================
        # 上传
        # ====================================================

        task.current_step = (
            "正在上传安装包"
        )

        task.progress = 10

        task.message = (
            "正在上传安装包"
        )

        db.commit()

        success, msg = copy_file_to_device(
            device,
            package,
            task_remote_file
        )

        if not success:

            task.status = "failed"

            task.message = str(
                msg
            )

            task.current_step = (
                "安装包上传失败"
            )

            db.commit()

            add_log(
                task_id,
                "安装包上传失败:"
                + str(msg),
                "ERROR",
            )

            return False

        update_task_progress(
            task_id,
            50,
            "上传完成",
        )

        add_log(
            task_id,
            "安装包上传完成",
        )

        # ====================================================
        # 安装
        # ====================================================

        task.status = "installing"

        task.current_step = (
            "正在启动安装程序"
        )

        task.progress = 55

        task.message = (
            "正在启动安装程序"
        )

        db.commit()

        success, result = install_remote(
            device,
            package,
            task_remote_file
        )

        print(
            "安装结果:",
            success,
            result,
        )

        if not success:

            task.status = "failed"

            task.message = str(
                result
            )

            task.current_step = (
                "安装程序启动失败"
            )

            db.commit()

            add_log(
                task_id,
                "安装程序启动失败:"
                + str(result),
                "ERROR",
            )

            return False

        # ====================================================
        # 安装程序已经启动
        # ====================================================

        install_type = (
            package.install_type
            or "gui"
        ).lower()

        if install_type in (
            "gui",
            "silent",
        ):

            update_task_progress(
                task_id,
                60,
                "安装程序已启动，等待安装完成",
            )

        else:

            update_task_progress(
                task_id,
                60,
                "安装程序执行完成",
            )

        add_log(
            task_id,
            f"{install_type}安装程序启动成功",
        )

        # ====================================================
        # 等待安装完成
        # ====================================================

        ok, msg = wait_install_complete(
            task_id,
            device,
            package,
            baseline
        )

        print(
            "等待结果:",
            ok,
            msg,
        )

        # ====================================================
        # 人工等待
        # ====================================================

        if not ok:

            if msg == "WAITING":

                print(
                    "任务进入人工等待状态"
                )

                add_log(
                    task_id,
                    "任务进入人工等待状态",
                )

                return True

            # ------------------------------------------------
            # 超时/等待失败
            # ------------------------------------------------

            task.status = "failed"

            task.message = str(
                msg
            )

            task.current_step = (
                "等待安装完成失败"
            )

            db.commit()

            add_log(
                task_id,
                "等待安装完成失败:"
                + str(msg),
                "ERROR",
            )

            return False

        # ====================================================
        # 后置处理
        # ====================================================

        task.current_step = (
            "执行安装后置处理"
        )

        task.progress = 85

        task.message = (
            "正在执行安装后置处理"
        )

        db.commit()

        ok, msg = execute_post_install(
            task_id,
            device,
            package
        )

        if not ok:

            task.status = "failed"

            task.message = str(
                msg
            )

            task.current_step = (
                "安装后置处理失败"
            )

            db.commit()

            add_log(
                task_id,
                "安装后置处理失败:"
                + str(msg),
                "ERROR",
            )

            return False

        # ====================================================
        # 最终验证
        # ====================================================

        task.status = "verifying"

        task.progress = 90

        task.current_step = (
            "开始验证安装结果"
        )

        task.message = (
            "正在验证软件是否安装成功"
        )

        db.commit()

        ok, msg = verify_install(
            device,
            package
        )

        print(
            "最终验证:",
            ok,
            msg,
        )

        # ====================================================
        # 成功
        # ====================================================

        if ok:

            task.status = "success"

            task.message = str(
                msg
            )

            task.current_step = (
                "部署完成"
            )

            update_task_progress(
                task_id,
                100,
                "部署完成",
            )

            add_log(
                task_id,
                "安装验证成功",
                "SUCCESS",
            )

        # ====================================================
        # 失败
        # ====================================================

        else:

            task.status = "failed"

            task.message = str(
                msg
            )

            task.current_step = (
                "安装验证失败"
            )

            add_log(
                task_id,
                "安装验证失败:"
                + str(msg),
                "ERROR",
            )

        db.commit()

        return (
            task.status == "success"
        )

    except Exception as e:

        print(
            "execute_task异常:",
            e,
        )

        if task:

            task.status = "failed"

            task.message = str(
                e
            )

            task.current_step = (
                "部署异常"
            )

            db.commit()

            try:

                add_log(
                    task_id,
                    "部署异常:"
                    + str(e),
                    "ERROR",
                )

            except Exception:
                pass

        return False

    finally:

        db.close()