import os
import time
import threading
import json
import re

from pathlib import Path
from datetime import datetime
# ============================================================
# 部署任务安装前基线保存目
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

BASELINE_DIR = BASE_DIR / "data" / "deployment_baselines"
# 自动安装完成检测间隔，单位：秒
AUTO_CHECK_INTERVAL = 2
VERIFY_RETRY_INTERVAL = 10
VERIFY_RETRY_COUNT = 6
from app.database.db import SessionLocal
from app.devices.model import Device
from app.packages.model import Package
from app.deployment.model import DeploymentTask
from app.deployment.logger import add_log
from app.deployment.service import update_task_progress
from app.deployment.psexec import (
    execute_remote_command,
    execute_remote_powershell,
    execute_remote_program,
    start_remote_program,
    execute_remote_system_command,
)
from app.deployment.smb import copy_file_to_share
from app.deployment.strategy import resolve_install_strategy
# ============================================================
# NexusDeploy 任务停止控制
# ============================================================

_TASK_STOP_EVENTS = {}
# ============================================================
# NexusDeploy 远程安装程序 PID
# task_id -> remote_pid
# ============================================================

_REMOTE_TASK_PIDS = {}
# ============================================================
# 人工安装确认事件
# task_id -> Event
# ============================================================

_MANUAL_CONFIRM_EVENTS = {}
_MANUAL_CONFIRM_RESULTS = {}

def get_task_stop_event(task_id):
    """
    获取指定任务的停止事件�?    
    如果任务第一次使用，则自动创建    
    """
    if task_id not in _TASK_STOP_EVENTS:
        _TASK_STOP_EVENTS[task_id] = threading.Event()

    return _TASK_STOP_EVENTS[task_id]


def request_task_stop(task_id):
    """
    请求停止指定任务    
    """
    event = get_task_stop_event(task_id)
    event.set()

    print("========================================")
    print("收到任务停止请求")
    print("task_id =", task_id)
    print("========================================")


def clear_task_stop(task_id):
    """
    清除指定任务的停止状态   
    新任务开始执行前调用   
    """
    event = get_task_stop_event(task_id)
    event.clear()


def is_task_stop_requested(task_id):
    """
    检查任务是否收到停止请求    
    """
    return get_task_stop_event(task_id).is_set()
def register_remote_pid(task_id, remote_pid):
    """
    记录任务对应的远程安装程序 PID，供后续检查和终止使用    
    """

    if not task_id:
        return

    if not remote_pid:
        return

    try:
        remote_pid = int(remote_pid)
    except (TypeError, ValueError):
        print(
            "警告：无法注册远程 PID，remote_pid =",
            remote_pid
        )
        return

    _REMOTE_TASK_PIDS[task_id] = remote_pid

    print("========================================")
    print("注册远程安装程序 PID")
    print("task_id =", task_id)
    print("remote_pid =", remote_pid)
    print("========================================")


def get_remote_pid(task_id):

    """
    获取任务当前记录的远程安装程PID    
    """

    return _REMOTE_TASK_PIDS.get(task_id)


def check_remote_pid(
    device,
    remote_pid
):
    """
    检查远程指�?PID 是否仍然运行�?
    返回True  = PID 仍然存在，进程正在运�?        
    False = PID 不存在，进程已经结束
    """

    if not remote_pid:
        print("检查远程PID 失败：remote_pid 为空")
        return False

    print("========================================")
    print("检查远程安装程序PID")
    print("device =", device.ip_address)
    print("remote_pid =", remote_pid)
    print("========================================")

    script = f"""
$pidToCheck = {int(remote_pid)}

$process = Get-Process -Id $pidToCheck -ErrorAction SilentlyContinue

if ($process) {{

    Write-Output "__NEXUS_PID_RESULT__:RUNNING"

}}
else {{

    Write-Output "__NEXUS_PID_RESULT__:EXITED"

}}

Write-Output "__NEXUS_PS_RESULT__:OK"
"""

    try:

        result = execute_remote_powershell(
            device.ip_address,
            device.username,
            device.password,
            script,
            interactive=False,
            wait=True
        )

        print("远程 PID 检查结果：")
        print(result)

        output = str(
            result.get("output", "")
        )

        if "__NEXUS_PID_RESULT__:RUNNING" in output:

            print(
                "远程安装程序仍在运行:",
                remote_pid
            )

            return True

        if "__NEXUS_PID_RESULT__:EXITED" in output:

            print(
                "远程安装程序已经退出:",
                remote_pid
            )

            return False

        print(
            "警告：没有检测到明确 PID 状态"
        )

        return False

    except Exception as e:

        print(
            "检查远程PID 发生异常:",
            e
        )

        return False
def check_remote_process_name(
    device,
    process_name
):
    """
    检查远程电脑上指定进程是否正在运行。
    参数，device远程设备process_name 进程名称，例如setup.exe返回        
    True  = 进程正在运行
    False = 进程不存在    
    """

    if not process_name:

        print(
            "检查远程进程失败：process_name 为空"
        )

        return False

    process_name = process_name.strip()

    print("========================================")
    print("检查远程安装进程")
    print("device =", device.ip_address)
    print("process_name =", process_name)
    print("========================================")

    script = f"""
$processName = "{process_name}"

$process = Get-Process -Name $processName -ErrorAction SilentlyContinue

if ($process) {{

    Write-Output "__NEXUS_PROCESS_RESULT__:RUNNING"

}}
else {{

    Write-Output "__NEXUS_PROCESS_RESULT__:EXITED"

}}

Write-Output "__NEXUS_PS_RESULT__:OK"
"""

    try:

        result = execute_remote_powershell(
            device.ip_address,
            device.username,
            device.password,
            script,
            interactive=False,
            wait=True
        )

        print("远程进程检查结果：")
        print(result)

        output = str(
            result.get("output", "")
        )

        if "__NEXUS_PROCESS_RESULT__:RUNNING" in output:

            print(
                "远程安装进程仍在运行:",
                process_name
            )

            return True

        if "__NEXUS_PROCESS_RESULT__:EXITED" in output:

            print(
                "远程安装进程已经退出:",
                process_name
            )

            return False

        print(
             "警告：没有检测到明确的进程状态"
        )

        return False

    except Exception as e:

        print(
            "检查远程安装进程发生异常:",
            e
        )

        return False
def terminate_remote_pid(
        device,
        task_id
):
    """
    结束指定任务对应的远程安装程序�?
    流程�?
    1. 根据 task_id 获取远程安装程序 PID
    2. 使用 PsExec SYSTEM 身份执行 taskkill
    3. 使用 /T 结束整个进程�?    
    4. 再次检�?PID
    5. 确认远程安装程序已经结束后返�?True
    """

    remote_pid = get_remote_pid(
        task_id
    )


    if not remote_pid:

        print("========================================")
        print("没有找到远程安装程序 PID")
        print("task_id =", task_id)
        print("========================================")

        return False


    print("========================================")
    print("准备结束远程安装程序")
    print("task_id =", task_id)
    print("remote_pid =", remote_pid)
    print("device =", device.ip_address)
    print("========================================")


    try:

        # ====================================================
        # 第一阶段�?        #
        # 使用 SYSTEM 权限执行 taskkill
        #
        # /PID 指定根进�?        # /T   同时结束子进�?        # /F   强制结束
        # ====================================================

        command = (
            f"taskkill "
            f"/PID {int(remote_pid)} "
            f"/T "
            f"/F"
        )


        print(
            "准备使用 SYSTEM 权限结束远程进程:"
        )

        print(
            "command =",
            command
        )


        result = execute_remote_system_command(
            device.ip_address,
            device.username,
            device.password,
            command,
            wait=True
        )


        print(
            "远程 SYSTEM taskkill 结果："
        )

        print(
            result
        )


        output = str(
            result.get(
                "output",
                ""
            )
        )


        # ====================================================
        # 第二阶段�?        #
        # taskkill 本身执行成功
        # ====================================================

        if result.get(
            "success",
            False
        ):

            print("========================================")
            print("SYSTEM taskkill 执行成功")
            print("task_id =", task_id)
            print("remote_pid =", remote_pid)
            print("========================================")


        else:

            print("========================================")
            print("SYSTEM taskkill 执行失败")
            print("task_id =", task_id)
            print("remote_pid =", remote_pid)
            print("output =", output)
            print("========================================")

            # 注意�?           
            # 即使 taskkill 返回失败�?            
            # # 仍然继续检�?PID�?        
            # 因为可能出现�?            
            ## PID 本来就已经结束�?            pass


        # ====================================================
        # 第三阶段�?        #
        # 再通过普通远�?PowerShell 检�?PID
        #
        # 这里检查的是：
        # 进程是否还存�?        #
        # 不再负责杀进程�?        
        # ====================================================

        check_script = f"""
        $pidToCheck = {int(remote_pid)}

        $process = Get-CimInstance Win32_Process `
            -Filter "ProcessId = $pidToCheck" `
            -ErrorAction SilentlyContinue

        if ($process)
        {{
            Write-Output "__NEXUS_PID_RESULT__:RUNNING"
        }}
        else
        {{
            Write-Output "__NEXUS_PID_RESULT__:EXITED"
        }}
        """


        check_result = execute_remote_powershell(
            device.ip_address,
            device.username,
            device.password,
            check_script,
            interactive=False,
            wait=True
        )


        print(
            "远程安装程序最后 PID 检查结果："
        )

        print(
            check_result
        )


        check_output = str(
            check_result.get(
                "output",
                ""
            )
        )


        # ====================================================
        # PID 已经消失
        # ====================================================

        if "__NEXUS_PID_RESULT__:EXITED" in check_output:

            print("========================================")
            print("远程安装程序已经结束")
            print("task_id =", task_id)
            print("remote_pid =", remote_pid)
            print("========================================")

            return True


        # ====================================================
        # PID 仍然存在
        # ====================================================

        if "__NEXUS_PID_RESULT__:RUNNING" in check_output:

            print("========================================")
            print("警告：远程安装程序仍然运行")
            print("task_id =", task_id)
            print("remote_pid =", remote_pid)
            print("========================================")

            return False


        # ====================================================
        # 无法判断
        # ====================================================

        print("========================================")
        print("无法确认远程安装程序是否已经结束")
        print("task_id =", task_id)
        print("remote_pid =", remote_pid)
        print("taskkill_output =", output)
        print("check_output =", check_output)
        print("========================================")

        return False


    except Exception as e:

        print("========================================")
        print("结束远程安装程序发生异常")
        print("task_id =", task_id)
        print("remote_pid =", remote_pid)
        print("error =", e)
        print("========================================")

        return False


def get_baseline_file(task_id):
    """
    获取指定任务的baseline文件
    """

    BASELINE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    return BASELINE_DIR / f"task_{task_id}.json"


def save_install_baseline(task_id, baseline):
    """
    持久化保存安装前 baseline�?    
    """

    path = get_baseline_file(task_id)

    with open(
        path,
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(
            baseline,
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(
        "安装基线已保存:",
        path,
    )


def load_install_baseline(task_id):
    """
    读取任务安装基线
    """

    path = get_baseline_file(task_id)

    if not path.exists():
        print(
            "未找到安装基线:",
            path,
        )
        return None

    try:
        with open(
            path,
            "r",
            encoding="utf-8",
        ) as f:
            baseline = json.load(f)

        print(
            "安装基线已读取:",
            baseline,
        )

        return baseline

    except Exception as e:
        print(
            "读取安装基线失败:",
            e,
        )
        return None


def delete_install_baseline(task_id):
    """
    任务最终完成后删除 baseline�?   
    """

    path = get_baseline_file(task_id)

    try:
        if path.exists():
            path.unlink()

        print(
            "安装基线已删除:",
            path,
        )

    except Exception as e:
        print(
            "清理安装基线失败:",
            e,
        )
# 每个部署任务独立的远程工作目。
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
    校验软件包部署配置是否完整、合法�?
    这里只负责检查配置，不执行安装，不连接远程设备�?    
    """

    # =========================
    # 1. 检查安装类型
    # =========================

    strategy = resolve_install_strategy(
        package
    )

    install_type = (
        strategy.get("install")
        or ""
    ).strip().lower()

    allowed_install_types = {
        "gui",
        "silent",
        "command",
    }

    if install_type not in allowed_install_types:
        return (
            False,
            f"未知安装类型: {install_type}",
        )

    # command 安装必须配置 install_command
    if install_type == "command":
        if not (package.install_command or "").strip():
            return (
                False,
                "install_strategy=command，但是未配置 install_command",
            )

    # =========================
    # 2. 检查安装等待方式
    # =========================

    strategy = resolve_install_strategy(
        package
    )

    wait_type = (
        strategy.get("wait")
        or ""
    ).strip().lower()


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
            f"未知安装等待方式: {wait_type}",
        )

    # process 等待方式必须配置进程�?    
    if wait_type == "process":
        if not (package.install_process or "").strip():
            return (
                False,
                "wait_strategy=process，但是未配置 install_process",
            )

    # time 等待方式必须配置有效时间
    if wait_type == "time":
        if package.wait_time is None:
            return (
                False,
                "wait_strategy=time，但未配置 wait_time",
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

   

    verify_type = strategy["verify"]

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
            f"未知验证类型: {verify_type}",
        )

    # =========================
    # 4. file 验证
    # =========================
    if verify_type == "file":
        if not (package.verify_file or "").strip():
            return (
                False,
                "verify_type=file，但未配置verify_file",
            )

    # =========================
    # 5. driver 验证
    # =========================
    if verify_type == "driver":
        if not (package.verify_driver or "").strip():
            return (
                False,
                "verify_type=driver，但未配置verify_driver",
            )

    # =========================
    # 6. process 验证
    # =========================
    if verify_type == "process":
        if not (package.verify_process or "").strip():
            return (
                False,
                "verify_type=process，但未配置verify_process",
            )

    # =========================
    # 7. command 验证
    # =========================
    if verify_type == "command":
        if not (package.verify_command or "").strip():
            return (
                False,
                "verify_type=command，但未配置verify_command",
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
# 构造任务独立远程目�?# ============================================================

def get_task_remote_dir(task_id):
    """
    获取当前部署任务的独立远程工作目录�?
    例如�?    C:/Temp/NexusDeploy/task_44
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
    获取当前任务的远程安装包完整路径�?    """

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
    在目标机器创建任务专属目录�?    
    """

    task_dir = get_task_remote_dir(task_id)

    # 使用 PowerShell 在远程主机创建任务目录。
    # Windows 路径作为普通字符串传入 PowerShell。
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
    将安装包复制到远程设备�?
    target_path 可以是目录：

        C:\\Temp

    也可以是完整目标文件�?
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
        # target_path 是目�?        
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
    获取远程安装程序路径�?
    target_path 如果本身�?exe�?    直接使用�?
    如果是目录，
    则拼�?package.saved_name�?    """

    target = Path(target_path)

    # --------------------------------------------------------
    # target_path 本身就是 exe
    # --------------------------------------------------------

    if target.suffix.lower() == ".exe":
        return str(target)

    # --------------------------------------------------------
    # target_path 是目�?    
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
    获取目标文件安装前状态�?
    返回�?
    {
        "exists": True/False,
        "size": 文件大小,
        "last_write": 最后修改时�?    }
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
def get_driver_state(
    device,
    verify_driver,
):
    """
    获取目标计算机中指定 INF 驱动的当前状态?
    verify_driver:
        例如�?            worldcup_device.inf

    返回�?
    {
        "exists": True/False,
        "published_name": "oem10.inf",
        "original_name": "worldcup_device.inf",
        "provider": "libusb-win32",
        "class_name": "libusb-win32 Usb Devices",
        "version": "1.2.6.0",
        "date": "02/23/2013",
        "signer": "libusb-win32 (WorldCup_Device.inf) [Self]"
    }

    这里只负责获取当前驱动状态�?    不负责判断本次安装是否成功�?    
    """

    if not verify_driver:

        return {
            "exists": False,
            "published_name": None,
            "original_name": None,
            "provider": None,
            "class_name": None,
            "version": None,
            "date": None,
            "signer": None,
        }

    inf_name = str(
        verify_driver
    ).strip()

    print("========================================")
    print("获取安装前驱动状态")
    print("目标 INF =", inf_name)
    print("========================================")

    # ========================================================
    # 1. PowerShell 脚本
    #
    # 注意�?    # 这里不使�?f-string�?    # 因此 PowerShell 中的 { } 不会�?Python 解释�?   
    # ========================================================

    script = r"""
$targetInf = "__TARGET_INF__"

$drivers = pnputil.exe /enum-drivers

$current = $null

foreach ($line in $drivers) {

    $text = $line.ToString().Trim()

    if ($text -match '^发布名称:\s*(.+)$') {

        if ($current -and
            $current["original_name"] -and
            $current["original_name"].ToLower() -eq $targetInf.ToLower()) {

            Write-Output "__NEXUS_DRIVER_FOUND__:YES"
            Write-Output ("__NEXUS_DRIVER_PUBLISHED__:" + $current["published_name"])
            Write-Output ("__NEXUS_DRIVER_ORIGINAL__:" + $current["original_name"])
            Write-Output ("__NEXUS_DRIVER_PROVIDER__:" + $current["provider"])
            Write-Output ("__NEXUS_DRIVER_CLASS__:" + $current["class_name"])
            Write-Output ("__NEXUS_DRIVER_VERSION__:" + $current["version"])
            Write-Output ("__NEXUS_DRIVER_DATE__:" + $current["date"])
            Write-Output ("__NEXUS_DRIVER_SIGNER__:" + $current["signer"])

            
        }

        $current = @{
            "published_name" = $matches[1].Trim()
            "original_name" = ""
            "provider" = ""
            "class_name" = ""
            "version" = ""
            "date" = ""
            "signer" = ""
        }

    }
    elseif ($text -match '^原始名称:\s*(.+)$') {

        if ($current) {
            $current["original_name"] = $matches[1].Trim()
        }

    }
    elseif ($text -match '^提供程序名称:\s*(.+)$') {

        if ($current) {
            $current["provider"] = $matches[1].Trim()
        }

    }
    elseif ($text -match '^类名:\s*(.+)$') {

        if ($current) {
            $current["class_name"] = $matches[1].Trim()
        }

    }
    elseif ($text -match '^驱动程序版本:\s*(.+)$') {

        if ($current) {

            $value = $matches[1].Trim()

            if ($value -match '^(.+?)\s+(.+)$') {

                $current["date"] = $matches[1].Trim()
                $current["version"] = $matches[2].Trim()

            }
            else {

                $current["version"] = $value

            }
        }

    }
    elseif ($text -match '^签名者姓�?\s*(.+)$') {

        if ($current) {
            $current["signer"] = $matches[1].Trim()
        }

    }
}

if ($current -and
    $current["original_name"] -and
    $current["original_name"].ToLower() -eq $targetInf.ToLower()) {

    Write-Output "__NEXUS_DRIVER_FOUND__:YES"
    Write-Output ("__NEXUS_DRIVER_PUBLISHED__:" + $current["published_name"])
    Write-Output ("__NEXUS_DRIVER_ORIGINAL__:" + $current["original_name"])
    Write-Output ("__NEXUS_DRIVER_PROVIDER__:" + $current["provider"])
    Write-Output ("__NEXUS_DRIVER_CLASS__:" + $current["class_name"])
    Write-Output ("__NEXUS_DRIVER_VERSION__:" + $current["version"])
    Write-Output ("__NEXUS_DRIVER_DATE__:" + $current["date"])
    Write-Output ("__NEXUS_DRIVER_SIGNER__:" + $current["signer"])

}
else {

    Write-Output "__NEXUS_DRIVER_FOUND__:NO"

}

Write-Output "__NEXUS_PS_RESULT__:OK"    
"""

    # ========================================================
    # 2. 插入目标 INF 名称
    # ========================================================

    escaped_inf = inf_name.replace(
        "'",
        "''",
    )

    script = script.replace(
        "__TARGET_INF__",
        escaped_inf,
    )

    # ========================================================
    # 3. 执行远程 PowerShell
    # ========================================================

    result = execute_remote_powershell(
        device.ip_address,
        device.username,
        device.password,
        script,
        wait=True,
    )

    print(
        "驱动状态查询结果:",
        result,
    )

    # ========================================================
    # 4. 远程执行失败
    # ========================================================

    if not result.get(
        "transport_success",
        False,
    ):

        print(
            "获取驱动状态失败：远程 PowerShell 执行失败"
        )

        return {
            "exists": False,
            "published_name": None,
            "original_name": None,
            "provider": None,
            "class_name": None,
            "version": None,
            "date": None,
            "signer": None,
        }

    # ========================================================
    # 5. 获取输出
    # ========================================================

    output = (
        result.get(
            "output",
            "",
        )
        or ""
    )

    # ========================================================
    # 6. 初始化状�?    # ========================================================

    state = {
        "exists": False,
        "published_name": None,
        "original_name": None,
        "provider": None,
        "class_name": None,
        "version": None,
        "date": None,
        "signer": None,
    }

    # ========================================================
    # 7. 解析 PowerShell 输出
    # ========================================================

    for line in output.splitlines():

        line = line.strip()

        if line == "__NEXUS_DRIVER_FOUND__:YES":

            state["exists"] = True

        elif line == "__NEXUS_DRIVER_FOUND__:NO":

            state["exists"] = False

        elif line.startswith(
            "__NEXUS_DRIVER_PUBLISHED__:"
        ):

            state["published_name"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_ORIGINAL__:"
        ):

            state["original_name"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_PROVIDER__:"
        ):

            state["provider"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_CLASS__:"
        ):

            state["class_name"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_VERSION__:"
        ):

            state["version"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_DATE__:"
        ):

            state["date"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

        elif line.startswith(
            "__NEXUS_DRIVER_SIGNER__:"
        ):

            state["signer"] = (
                line.split(
                    ":",
                    1,
                )[1].strip()
            )

    # ========================================================
    # 8. 输出结果
    # ========================================================

    print("========================================")
    print("当前驱动状态:")
    print(state)
    print("========================================")

    return state

# ============================================================
# 获取安装前验证状态
# ============================================================

def capture_install_baseline(
    task_id,
    device,
    package,
):
    """
    在安装程序启动之前记录安装前验证基线�?
    支持�?
        file
        driver
        multi

    multi 模式下：
        如果配置 verify_file
            -> 记录文件基线

        如果配置 verify_driver
            -> 记录驱动基线
    """

    print("========================================")
    print("开始记录安装前验证基线")
    print("task_id =", task_id)
    print("========================================")

    baseline = {
        "file": None,
        "driver": None,
    }

    # ========================================================
    # 1. 获取统一验证策略
    # ========================================================

    strategy = resolve_install_strategy(
        package
    )

    verify_type = (
        strategy.get("verify")
        or "none"
    ).lower().strip()

    print(
        "安装前验证策略:",
        verify_type,
    )

    # ========================================================
    # 2. 文件基线
    #
    # file�?    #     记录 verify_file
    #
    # multi�?    #     如果配置 verify_file，也记录
    # ========================================================

    if verify_type in (
        "file",
        "multi",
    ):

        if package.verify_file:

            print(
                "记录安装前文件状态:",
                package.verify_file,
            )

            baseline["file"] = get_file_state(
                device,
                package.verify_file,
            )

        else:

            print(
                "警告：",
                "验证策略",
                verify_type,
                "但是没有配置 verify_file"
            )

            baseline["file"] = None

    # ========================================================
    # 3. 驱动基线
    #
    # driver�?    #     记录 verify_driver
    #
    # multi�?    #     如果配置 verify_driver，也记录
    # ========================================================

    if verify_type in (
        "driver",
        "multi",
    ):

        if package.verify_driver:

            print(
                "记录安装前驱动状态:",
                package.verify_driver,
            )

            baseline["driver"] = get_driver_state(
                device,
                package.verify_driver,
            )

        else:

            print(
                "警告",
                "验证策略",
                verify_type,
                "但是没有配置 verify_driver"
            )

            baseline["driver"] = None

    # ========================================================
    # 4. 记录基线时间
    # ========================================================

    baseline["captured_at"] = (
        datetime.utcnow().isoformat()
    )

    # ========================================================
    # 5. 输出最终基线
    # ========================================================

    print("========================================")
    print("安装前基线:")
    print(baseline)
    print("========================================")

    # ========================================================
    # 6. 保存基线
    # ========================================================

    save_install_baseline(
        task_id,
        baseline,
    )

    return baseline


# ============================================================s
# 远程安装
# ============================================================

def install_remote(
    device,
    package,
    target_path,
):
    """
    启动远程安装程序�?
    target_path 应该是任务专属的远程安装包完整路径�?
    例如�?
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

   
    strategy = resolve_install_strategy(
        package
    )


    print(
        "安装策略:",
        strategy
    )
    install_type = strategy["install"]
    if install_type == "auto":

        install_type = "gui"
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
            "静默安装程序已经启动"
            "等待安装完成检测...",
        )

    if install_type == "gui":

        print(
            "GUI安装程序已经启动"
            "等待安装完成检测...",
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
    执行安装后的额外命令�?    
    例如�?        安装后需要执行某些命令�?    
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
# 自动检测安装条件
# ============================================================

def check_file_condition(
    device,
    package,
    baseline=None,
):
    """
    自动检测验证文件状态。

    判断原则：

    1. 验证文件不存在
       -> 安装尚未完成

    2. 验证文件存在，且没有安装前基线
       -> 安装完成

    3. 安装前文件不存在，安装后出现
       -> 安装完成

    4. 安装前文件存在：
       - 文件大小变化
       - 最后修改时间变化
       -> 安装完成

    5. 安装前文件已经存在，安装后完全没有变化
       -> 不能仅凭“没有变化”判断安装失败。
          如果最终验证策略就是检查该文件存在，
          则目标状态已经满足，因此返回 True。

    注意：
    “本次部署是否产生变化”和“最终软件是否满足安装条件”
    是两个不同概念。
    """

    if not package.verify_file:
        return (
            False,
            "未配置验证文件",
        )

    verify_file = str(package.verify_file)
    print(
        "DEBUG verify_file_mode =",
        getattr(
            package,
            "verify_file_mode",
            None,
        )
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
        "自动文件检测结果",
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

    # ========================================================
    # 1. 当前文件不存在
    # ========================================================

    if not current["exists"]:
        return (
            False,
            "安装文件尚未出现",
        )

    # ========================================================
    # 2. 没有安装前基线
    # ========================================================

    if not baseline:

        mode = (
            getattr(
                package,
                "verify_file_mode",
                "exist",
            )
            or "exist"
        ).lower()


        if mode == "exist":

            return (
                True,
                "文件存在，验证成功",
            )


        elif mode == "change":

            return (
                False,
                "缺少安装前基线，无法判断文件变化",
            )


        elif mode == "new":

            return (
                False,
                "缺少安装前基线，无法判断新文件",
            )


        else:

            return (
                True,
                f"未知文件验证模式 {mode}，按存在验证",
            )

    # ========================================================
    # 3. 安装前文件不存在，安装后出现
    # ========================================================

    if not old.get(
        "exists",
        False,
    ):
        return (
            True,
            "检测到新安装文件",
        )

    # ========================================================
    # 4. 安装前文件存在
    #
    # 判断是否发生变化
    # ========================================================

    if current["exists"]:

        # ----------------------------------------------------
        # 4.1 文件大小发生变化
        # ----------------------------------------------------

        if (
            old.get("size") is not None
            and current.get("size") is not None
            and old.get("size") != current.get("size")
        ):
            return (
                True,
                "检测到安装文件大小变化",
            )

        # ----------------------------------------------------
        # 4.2 文件最后修改时间发生变化
        # ----------------------------------------------------

        if (
            old.get("last_write")
            and current.get("last_write")
            and old.get("last_write") != current.get("last_write")
        ):
            return (
                True,
                "检测到安装文件时间变化",
            )

        # ========================================================
        # 4.3 文件没有变化
        # ========================================================

        mode = (
            getattr(
                package,
                "verify_file_mode",
                "exist",
            )
            or "exist"
        ).lower()


        # --------------------------------------------------------
        # exist:
        #
        # 只关心最终状态
        #
        # 文件存在即可
        # --------------------------------------------------------

        if mode == "exist":

            return (
                True,
                "目标软件文件已经存在，最终验证条件满足",
            )


        # --------------------------------------------------------
        # change:
        #
        # 要求安装过程导致文件变化
        #
        # 文件大小和时间都没有变化
        # 认为无法证明本次安装产生效果
        # --------------------------------------------------------

        if mode == "change":

            return (
                False,
                "文件存在，但安装前后没有检测到变化",
            )


        # --------------------------------------------------------
        # new:
        #
        # 要求安装产生新文件
        #
        # 但是文件安装前已经存在
        # --------------------------------------------------------

        if mode == "new":

            return (
                False,
                "文件安装前已经存在，不满足新文件验证条件",
            )


        # --------------------------------------------------------
        # 未知模式
        # --------------------------------------------------------

        return (
            True,
            f"未知文件验证模式 {mode}，按 exist 处理",
        )

    # ========================================================
    # 5. 兜底
    # ========================================================

    return (
        False,
        "安装文件尚未出现",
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
    检查当前安装是否已经满足配置的最终验证条件。

    用于：
        wait_install_complete()

    支持：
        none
        file
        driver
        process
        command
        multi

    注意：
        本函数判断的是“当前最终状态是否满足安装条件”，
        而不是判断“本次部署是否一定产生了变化”。

        因此：
            文件已经存在       -> 可以成功
            驱动已经存在       -> ALREADY_PRESENT，可以成功
            文件发生变化       -> 成功
            驱动发生更新       -> 成功
    """

    strategy = resolve_install_strategy(
        package
    )

    print(
        "自动检测安装策略:",
        strategy,
    )

    verify_type = (
        strategy.get("verify")
        or "none"
    ).lower().strip()

    print(
        "自动检测验证类型:",
        verify_type,
    )

    # ========================================================
    # none
    # ========================================================

    if verify_type == "none":

        return (
            True,
            "未配置自动验证条件",
        )

    # ========================================================
    # file
    # ========================================================

    if verify_type == "file":

        ok, message = check_file_condition(
            device,
            package,
            baseline,
        )

        print(
            "文件自动检测结果:",
            ok,
            message,
        )

        return (
            ok,
            message,
        )

    # ========================================================
    # driver
    # ========================================================

    if verify_type == "driver":

        ok, message, driver_status = verify_driver_install(
            device,
            package,
            baseline,
        )

        print(
            "驱动自动检测结果:",
            ok,
            message,
            driver_status,
        )

        return (
            ok,
            f"[{driver_status}] {message}",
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

        print(
            "自动进程检测结果:",
            result,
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
                "验证进程存在",
            )

        return (
            False,
            "验证进程不存在",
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

        print(
            "自动命令检测结果:",
            result,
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

        print(
            "开始执行 multi 自动检测"
        )

        # ----------------------------------------------------
        # 1. 文件
        # ----------------------------------------------------

        if package.verify_file:

            ok, message = check_file_condition(
                device,
                package,
                baseline,
            )

            print(
                "multi 文件验证结果:",
                ok,
                message,
            )

            results.append(
                (
                    "file",
                    ok,
                    message,
                    None,
                )
            )

        # ----------------------------------------------------
        # 2. 驱动
        # ----------------------------------------------------

        if package.verify_driver:

            ok, message, driver_status = verify_driver_install(
                device,
                package,
                baseline,
            )

            print(
                "multi 驱动验证结果:",
                ok,
                f"[{driver_status}]",
                message,
            )

            # 注意：
            #
            # ALREADY_PRESENT 不再强制改成 False。
            #
            # verify_driver_install() 已经负责判断：
            #
            #   INSTALLED
            #   UPDATED
            #   ALREADY_PRESENT
            #   NOT_FOUND
            #
            # 如果它返回 ok=True，
            # 就应该保持 True。

            results.append(
                (
                    "driver",
                    ok,
                    message,
                    driver_status,
                )
            )

        # ----------------------------------------------------
        # 3. 进程
        # ----------------------------------------------------

        if package.verify_process:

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

                if process_name.lower() in output.lower():

                    ok = True
                    message = (
                        "验证进程存在"
                    )

                else:

                    ok = False
                    message = (
                        "验证进程不存在"
                    )

            print(
                "multi 进程验证结果:",
                ok,
                message,
            )

            results.append(
                (
                    "process",
                    ok,
                    message,
                    None,
                )
            )

        # ----------------------------------------------------
        # 4. 自定义命令
        # ----------------------------------------------------

        if package.verify_command:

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

            print(
                "multi 命令验证结果:",
                ok,
                message,
            )

            results.append(
                (
                    "command",
                    ok,
                    message,
                    None,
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
        # 汇总
        # ----------------------------------------------------

        failed = []
        success = []

        for (
            verify_name,
            ok,
            message,
            driver_status,
        ) in results:

            print(
                "multi 验证结果:",
                verify_name,
                ok,
                message,
                driver_status,
            )

            if ok:

                if driver_status:

                    success.append(
                        f"{verify_name}: "
                        f"[{driver_status}] "
                        f"{message}"
                    )

                else:

                    success.append(
                        f"{verify_name}: {message}"
                    )

            else:

                if driver_status:

                    failed.append(
                        f"{verify_name}: "
                        f"[{driver_status}] "
                        f"{message}"
                    )

                else:

                    failed.append(
                        f"{verify_name}: {message}"
                    )

        # ----------------------------------------------------
        # 全部成功
        # ----------------------------------------------------

        if not failed:

            return (
                True,
                "多条件自动检测通过: "
                + "; ".join(success),
            )

        # ----------------------------------------------------
        # 存在失败条件
        # ----------------------------------------------------

        return (
            False,
            "多条件自动检测未通过: "
            + "; ".join(failed),
        )

    # ========================================================
    # 未知验证类型
    # ========================================================

    return (
        False,
        f"未知验证类型: {verify_type}",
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
    等待安装完成�?
    新策略统一使用�?        install_strategy
        wait_strategy
        verify_strategy

    wait_strategy 支持�?        auto
        manual
        process
        time
        none

    auto�?        自动轮询 check_install_condition()

    manual�?        暂停任务，等待人工确�?
    process�?        等待安装进程退�?
    time�?        固定等待指定秒数

    none�?        不等�?    
    """
    if is_task_stop_requested(task_id):
        print("任务已经收到停止请求")
        return (False, "CANCELLED")
    
    strategy = resolve_install_strategy(package)

    wait_type = (
        strategy.get("wait")
        or "auto"
    ).lower()

    install_type = (
        strategy.get("install")
        or "auto"
    ).lower()

    # ========================================================
    # GUI安装必须进入人工等待流程
    # ========================================================

    if install_type == "gui":

        wait_type = "manual"

    
    print("========================================")
    print("等待安装完成")
    print("最终策略 =", strategy)
    print("等待类型 =", wait_type)
    print("安装类型 =", install_type)
    print("========================================")

    # ========================================================
    # 1. none
    # ========================================================

    if wait_type == "none":

        print(
            "wait_strategy=none，跳过等待"
        )

        return (
            True,
            "无需等待",
        )

    # ========================================================
    # 2. time
    # ========================================================

    if wait_type == "time":

        wait_seconds = (
            package.wait_time
            or 300
        )

        print(
            "固定等待:",
            wait_seconds,
            "秒",
        )

        time.sleep(
            wait_seconds
        )

        return (
            True,
            f"固定等待 {wait_seconds} 秒完成",
        )

    # ========================================================
    # 3. manual
    # ========================================================
    #
    # GUI / 人工安装：
    #
    # 1. 远程安装向导由用户手动操作
    # 2. NexusDeploy 后台持续检查安装条件
    # 3. 安装器进程是否退出，只作为辅助信息
    # 4. 真正的完成条件由 check_install_condition() 决定
    #
    # 这样可以兼容：
    #   - 安装器提前退出
    #   - 安装器一直存在
    #   - 安装文件已经存在
    #   - 安装文件新出现
    #   - 驱动安装
    #   - 进程验证
    #   - multi 多条件验证
    #
    # ========================================================

    if wait_type == "manual":

        wait_seconds = package.wait_time or 600

        update_task_progress(
            task_id,
            70,
            "等待人工完成 GUI 安装，系统正在自动检测安装结果"
        )

        db = SessionLocal()

        try:
            task = (
                db.query(DeploymentTask)
                .filter(DeploymentTask.id == task_id)
                .first()
            )

            if task:
                task.status = "waiting_user"
                task.progress = 70
                task.current_step = "等待人工完成 GUI 安装"
                task.message = (
                    "远程安装程序已经启动，请在目标电脑完成安装向导。"
                    "系统将持续自动检测安装结果。"
                )
                db.commit()

        finally:
            db.close()

        elapsed = 0

        while elapsed < wait_seconds:

            # ====================================================
            # 1. 用户停止任务
            # ====================================================

            if is_task_stop_requested(task_id):

                print("========================================")
                print("GUI人工安装等待期间收到停止请求")
                print("task_id =", task_id)
                print("========================================")

                return False, "CANCELLED"

            # ====================================================
            # 2. 先检查真正的安装条件
            #
            # 注意：
            # 这里不再要求安装器 PID 必须退出。
            #
            # 因为：
            #   安装器仍然存在 ≠ 安装没有完成
            #   安装器退出 ≠ 安装一定成功
            #
            # 真正的判断依据是 verify_strategy。
            # ====================================================

            success, message = check_install_condition(
                device,
                package,
                baseline
            )

            print("========================================")
            print("GUI人工安装自动检测")
            print("task_id =", task_id)
            print("success =", success)
            print("message =", message)
            print("========================================")

            if success:

                print("========================================")
                print("GUI安装完成")
                print("安装条件检测成功")
                print("========================================")

                update_task_progress(
                    task_id,
                    85,
                    "自动检测到 GUI 安装完成"
                )

                return (
                    True,
                    "GUI安装条件满足"
                )

            # ====================================================
            # 3. 检查安装器 PID
            #
            # 这里只记录状态，不再阻塞安装结果检测。
            # ====================================================

            remote_pid = get_remote_pid(task_id)

            if remote_pid:

                process_running = check_remote_pid(
                    device,
                    remote_pid
                )

                print(
                    "GUI安装器 PID 状态 =",
                    process_running,
                    "PID =",
                    remote_pid
                )

            # ====================================================
            # 4. 检查配置的安装进程
            #
            # 同样只作为辅助状态。
            # ====================================================

            install_process_name = None

            if package.install_process:

                install_process_name = (
                    package.install_process.strip()
                )

                if install_process_name.lower().endswith(".exe"):
                    install_process_name = (
                        install_process_name[:-4]
                    )

            if install_process_name:

                install_process_running = (
                    check_remote_process_name(
                        device,
                        install_process_name
                    )
                )

                print(
                    "配置安装进程状态 =",
                    install_process_running,
                    "process =",
                    install_process_name
                )

            # ====================================================
            # 5. 尚未完成，继续等待
            # ====================================================

            update_task_progress(
                task_id,
                70,
                "等待人工完成 GUI 安装，系统正在自动检测"
            )

            time.sleep(
                AUTO_CHECK_INTERVAL
            )

            elapsed += AUTO_CHECK_INTERVAL

        # ========================================================
        # 6. 超时
        # ========================================================

        print("========================================")
        print("GUI人工安装等待超时")
        print("task_id =", task_id)
        print("wait_seconds =", wait_seconds)
        print("========================================")

        return (
            False,
            f"GUI安装等待超时: {wait_seconds} 秒"
        )
    # ========================================================
    # 4. process
    # ========================================================

    if wait_type == "process":

        if not package.install_process:

            print(
                "未配置安装进程，跳过进程等待"
            )

            return (
                True,
                "未配置安装进程，跳过等待",
            )

        process_name = (
            package.install_process.strip()
        )

        wait_seconds = (
            package.wait_time
            or 300
        )

        print(
            "等待安装进程结束:",
            process_name,
        )

        print(
            "最大等待时间 =",
            wait_seconds,
            "秒",
        )

        elapsed = 0

        while elapsed < wait_seconds:

            running = check_remote_process(
                device,
                process_name,
            )

            print(
                "安装进程:",
                process_name,
                "运行状态=",
                running,
                "已等待=",
                elapsed,
            )

            if not running:

                return (
                    True,
                    "安装进程已经结束",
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
    # 5. auto
    # ========================================================

    if wait_type == "auto":

        wait_seconds = package.wait_time or 300

        remote_pid = get_remote_pid(task_id)

        install_process_name = None

        if package.install_process:

            install_process_name = (
                package.install_process.strip()
            )

            if install_process_name.lower().endswith(".exe"):

                install_process_name = (
                    install_process_name[:-4]
                )

        elapsed = 0

        # ========================================================
        # 第一阶段�?        
        # 等待远程安装程序真正退�?        
        # ========================================================

        while elapsed < wait_seconds:

            # ----------------------------------------------------
            # 检查用户停止请求
            # ----------------------------------------------------

            if is_task_stop_requested(task_id):

                print("========================================")
                print("等待期间收到任务停止请求")
                print("task_id =", task_id)
                print("========================================")

                return False, "CANCELLED"

            # ----------------------------------------------------
            # 检查远程安装程�?PID
            # ----------------------------------------------------

            if remote_pid:

                process_running = check_remote_pid(
                    device,
                    remote_pid
                )

                print(
                    "远程安装程序 PID 运行状态=",
                    process_running
                )

                if process_running:

                    print(
                        "远程安装程序仍在运行:",
                        remote_pid
                    )

                    update_task_progress(
                        task_id,
                        60,
                        "安装程序正在运行"
                    )

                    time.sleep(
                        AUTO_CHECK_INTERVAL
                    )

                    elapsed += AUTO_CHECK_INTERVAL

                    continue

                # =================================================
                # 重点�?                # PID 已经退�?                #
                # 这里绝对不能 continue
                # 必须进入后面的安装进程检查和最终验�?                
                # =================================================

                print("========================================")
                print("远程安装程序 PID 已经退出")
                print("remote_pid =", remote_pid)
                print("========================================")

            # ----------------------------------------------------
            # 如果配置?install_process
            # 再检查配置的安装进程
            # ----------------------------------------------------

            if install_process_name:

                install_process_running = (
                    check_remote_process_name(
                        device,
                        install_process_name
                    )
                )

                print(
                    "配置安装进程运行状态=",
                    install_process_running
                )

                if install_process_running:

                    print(
                        "配置安装进程仍在运行:",
                        install_process_name
                    )

                    update_task_progress(
                        task_id,
                        60,
                        "安装相关进程正在运行"
                    )

                    time.sleep(
                        AUTO_CHECK_INTERVAL
                    )

                    elapsed += AUTO_CHECK_INTERVAL

                    continue

                print(
                    "配置安装进程已经退出"
                )

            # ====================================================
            # 到这里说明：
            #
            # 1. remote_pid 已退出
            # 2. install_process 如果配置了，也已经退出
            # 所以现在必须离开“等待进程”阶段
            # ====================================================

            print("========================================")
            print("安装程序以及相关安装进程已经结束")
            print("停止进程等待循环")
            print("开始检查安装结果")
            print("task_id =", task_id)
            print("========================================")

            break

        # ========================================================
        # 第二阶段�?        
        # 判断是不是因为超时退�?        
        # ========================================================

        if elapsed >= wait_seconds:

            # 再检查一次停止请求
            if is_task_stop_requested(task_id):

                print("等待超时前收到停止请求")

                return False, "CANCELLED"

            print("========================================")
            print("等待安装程序超时")
            print("task_id =", task_id)
            print("wait_seconds =", wait_seconds)
            print("========================================")

            return (
                False,
                f"安装程序等待超时: {wait_seconds} 秒"
            )

        # ========================================================
        # 第三阶段?        
        # 安装程序已经退?        
        # 现在才开始安装结果验?       
        # ========================================================

        print("========================================")
        print("安装程序已经退出")
        print("开始进行安装结果验证")
        print("========================================")


        # ============================================================
        # 第二阶段?       
        # 安装程序退出以后，重复检查安装结?       
        # ============================================================

        last_message = "安装结果验证失败"


        for attempt in range(
            1,
            VERIFY_RETRY_COUNT + 1
        ):

            # --------------------------------------------------------
            # 每一次验证之前，都检查用户有没有点击“停止当前任务”        
            # --------------------------------------------------------

            if is_task_stop_requested(task_id):

                print("========================================")
                print("安装结果验证期间收到任务停止请求")
                print("task_id =", task_id)
                print("========================================")

                return False, "CANCELLED"


            print("========================================")
            print(
                "开始第",
                attempt,
                "次安装结果验证"
            )
            print(
                "共最多验证",
                VERIFY_RETRY_COUNT,
                "次"
            )
            print("task_id =", task_id)
            print("========================================")


            # --------------------------------------------------------
            # 执行一次真正的安装结果检查
            # --------------------------------------------------------

            success, message = check_install_condition(
                device,
                package,
                baseline,
            )


            last_message = message


            print(
                "========================================",
                attempt,
                "次安装结果验证",
                success,
                message,
            )


            # --------------------------------------------------------
            # 验证成功
            # --------------------------------------------------------

            if success:

                print("========================================")
                print("安装结果验证成功")
                print("验证次数 =", attempt)
                print("task_id =", task_id)
                print("========================================")


                update_task_progress(
                    task_id,
                    85,
                    "自动检测到安装完成"
                )


                return True, message


            # --------------------------------------------------------
            # 本次验证失败
            # --------------------------------------------------------

            print("========================================")
            print(
                "========================================",
                attempt,
                "次安装结果验证未通过"
            )
            print("原因 =", message)
            print("========================================")


            # --------------------------------------------------------
            # 如果已经达到最大验证次数
            # 就不再等待，直接失败
            # --------------------------------------------------------

            if attempt >= VERIFY_RETRY_COUNT:

                print("========================================")
                print("安装结果验证达到最大重试次数")
                print("VERIFY_RETRY_COUNT =", VERIFY_RETRY_COUNT)
                print("task_id =", task_id)
                print("最终验证结果 =", last_message)
                print("========================================")

                return False, last_message


    # --------------------------------------------------------
    # 还有下一次验证
    # 等待 VERIFY_RETRY_INTERVAL 秒
    # 这里不要直接调用 time.sleep()
    # time.sleep(VERIFY_RETRY_INTERVAL)
    #
    # 因为用户在等待期间点击“停止当前任务”时�?    
    # 我们希望能够尽快响应�?   
    # --------------------------------------------------------

    print("========================================")
    print(
        "安装结果暂未满足验证条件"
    )
    print(
        "等待",
        VERIFY_RETRY_INTERVAL,
        "秒后进行下一次验证"
    )
    print("========================================")


    for wait_second in range(
        VERIFY_RETRY_INTERVAL
    ):

        # ----------------------------------------------------
        # 等待期间持续检查停止请求      
        # ----------------------------------------------------

        if is_task_stop_requested(task_id):

            print("========================================")
            print("验证重试等待期间收到任务停止请求")
            print("task_id =", task_id)
            print("========================================")

            return False, "CANCELLED"


        time.sleep(1)


        # ----------------------------------------------------
        # 每秒打印一次等待状态，方便调试
        # ----------------------------------------------------

        print(
            "验证重试等待:",
            wait_second + 1,
            "/",
            VERIFY_RETRY_INTERVAL,
            "秒"
        )


        # ============================================================
        # 理论上不会走到这里，因为上面已经 return 了       
        # ============================================================

    return False, last_message

    

def verify_file_install(
    device,
    package,
    baseline=None,
):
    """
    最终确认验证文件
    这里的职责是       
    判断安装完成后，目标文件是否存在
    注意baseline 主要用于安装过程中的“变化检测”，不作为最终文件存在验证的必要条件�?
    最终验证逻辑�?文件不存在：验证失败文件存在验证成功这样可以避免安装前文件已经存+安装后文件大小和时间没有变化=被错误判断为安装失败如果需要严格确认“本次安装确实修改了文件”，
    应该使用 check_file_condition()而不是在最�?verify_file_install() 中判断安装失败  
      
    """

    # --------------------------------------------------------
    # 检查是否配置验证文件
    # # --------------------------------------------------------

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

    # --------------------------------------------------------
    # 远程检查文件是否存在   
    # --------------------------------------------------------

    script = f"""
$path = '{escaped_path}'

if (Test-Path -LiteralPath $path) {{
    $item = Get-Item -LiteralPath $path

    Write-Output "__NEXUS_VERIFY_FILE__:YES"
    Write-Output ("__NEXUS_VERIFY_SIZE__:" + $item.Length)
    Write-Output ("__NEXUS_VERIFY_LASTWRITE__:" + $item.LastWriteTimeUtc.ToString("o"))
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

    # --------------------------------------------------------
    # 远程命令执行失败
    # --------------------------------------------------------

    if not result.get(
        "transport_success",
        False,
    ):
        return (
            False,
            "远程文件验证执行失败",
        )

    # --------------------------------------------------------
    # 解析远程输出
    # --------------------------------------------------------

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

        if line == "__NEXUS_VERIFY_FILE__:YES":

            current["exists"] = True

        elif line == "__NEXUS_VERIFY_FILE__:NO":

            current["exists"] = False

        elif line.startswith(
            "__NEXUS_VERIFY_SIZE__:"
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
            "__NEXUS_VERIFY_LASTWRITE__:"
        ):

            current["last_write"] = (
                line.split(
                    ":",
                    1,
                )[1]
            )

    print(
        "最终文件状态:",
        current,
    )

    # --------------------------------------------------------
    # 文件不存在
    # --------------------------------------------------------

    if not current["exists"]:

        return (
            False,
            "文件不存在，验证失败",
        )

    # --------------------------------------------------------
    # 文件存在
    # --------------------------------------------------------

    return (
        True,
        "目标文件存在，最终文件验证成功",
    )

# ============================================================
# 最终安装结果验证
# ============================================================




def verify_driver_install(
    device,
    package,
    baseline=None,
):
    """
    最终验�?Windows Driver Store 中的指定驱动�?
    驱动验证采用“最终状态验证”模型�?
    状态：

        1. NOT_FOUND
           安装后没有找到目标驱�?           -> 验证失败

        2. INSTALLED
           安装前不存在
           安装后存�?           -> 验证成功

        3. ALREADY_PRESENT
           安装前已经存�?           安装后仍然存�?           状态没有变�?           -> 验证成功

        4. UPDATED
           安装前已经存�?           安装后仍然存�?           但是驱动状态发生变�?           -> 验证成功

    注意�?
        “本次安装是否真正修改了驱动�?        �?        “安装完成后驱动是否满足要求�?
        是两个不同的问题�?
    NexusDeploy 当前采用�?
        安装完成后的最终状态满足要�?        -> 验证成功

    因此�?
        驱动原本已经存在
        安装后仍然存�?
        也属于验证成功�?    
    """

    if not package.verify_driver:

        return (
            False,
            "未配置驱动INF名称",
          
        )

    inf_name = (
        package.verify_driver.strip()
    )

    print("========================================")
    print("开始最终驱动安装验证")
    print("目标 INF =", inf_name)
    print("========================================")

    # ============================================================
    # 1. 获取安装后的驱动状态
    # ============================================================

    current = get_driver_state(
        device,
        inf_name,
    )

    print("========================================")
    print("安装后驱动状态")
    print(current)
    print("========================================")

    # ============================================================
    # 2. 安装后不存在
    # ============================================================

    if not current.get(
        "exists",
        False,
    ):

        print("========================================")
        print("驱动验证失败")
        print("原因：安装后没有找到目标驱动")
        print("INF =", inf_name)
        print("========================================")

        return (
            False,
            f"驱动包未安装: {inf_name}",
            "NOT_FOUND",
        )

    # ============================================================
    # 3. 没有 baseline
    # ============================================================

    if not baseline:

        print("========================================")
        print("驱动验证成功")
        print("原因：安装后检测到目标驱动")
        print("没有安装前基线，因此无法判断")
        print("该驱动是否由本次安装新增或更新")
        print("INF =", inf_name)
        print("========================================")

        return (
            True,
            f"[INSTALLED]检测到驱动{inf_name}",
            "INSTALLED",
        )

    # ============================================================
    # 4. 获取安装前驱动状态
    # ============================================================

    old = (
        baseline.get("driver")
        or {}
    )

    old_exists = old.get(
        "exists",
        False,
    )

    # ============================================================
    # 5. 安装前不存在
    # ============================================================

    if not old_exists:

        print("========================================")
        print("驱动安装验证成功")
        print("状态= INSTALLED")
        print("原因：安装前不存在，安装后出现")
        print("INF =", inf_name)
        print("========================================")

        return (
            True,
            f"[INSTALLED]检测到新安装驱动{inf_name}",
            "INSTALLED",
        )

    # ============================================================
    # 6. 安装前已经存在，安装后仍然存在
    #   继续比较安装前后状态是否发生变化  
    # ============================================================

    compare_fields = [
        "published_name",
        "original_name",
        "provider",
        "class_name",
        "version",
        "date",
        "signer",
    ]

    changed_fields = []

    for field in compare_fields:

        old_value = old.get(
            field
        )

        new_value = current.get(
            field
        )

        if (
            old_value is not None
            and new_value is not None
            and str(old_value).strip().lower()
            != str(new_value).strip().lower()
        ):

            changed_fields.append(
                field
            )

            print(
                "驱动字段发生变化:",
                field,
                "|",
                old_value,
                "->",
                new_value,
            )

    # ============================================================
    # 7. 安装前已经存在，但是状态发生变化    
    # ============================================================

    if changed_fields:

        print("========================================")
        print("驱动安装验证成功")
        print("状态= UPDATED")
        print("原因：安装前后驱动状态发生变化")
        print("变化字段 =", changed_fields)
        print("INF =", inf_name)
        print("========================================")

        return (
            True,
            "[UPDATED] "
            "驱动状态发生变化，"
            "检测到本次安装更新或重新安装驱动" 
            + inf_name,
            "UPDATED",
        )

    # ============================================================
    # 8. 安装前已经存在，安装后仍然存 
    # 并且状态完全没有变
    #这里不再判定失败  
    #============================================================

    print("========================================")
    print("驱动安装验证成功")
    print("状态= ALREADY_PRESENT")
    print("原因：安装前驱动已经存在，安装后驱动仍然存在")
    print("安装前驱动已经存在")
    print("安装后驱动仍然存在")
    print("驱动状态没有发生变化")
    print("说明目标驱动已经满足当前验证条件")
    print("INF =", inf_name)
    print("========================================")

    return (
        True,
        "[ALREADY_PRESENT] "
        "目标驱动已经存在，"
        "安装后驱动状态正常"
        + inf_name,
        "ALREADY_PRESENT",
    )

def check_remote_process(
    device,
    process_name
):


    ps = f"""
Get-Process |
Where-Object {{$_.ProcessName -like '*{process_name}*'}} |
Select-Object ProcessName
"""


    result = execute_remote_powershell(
        device,
        ps
    )


    if not result["success"]:

        return False


    output=result["output"]


    if process_name.lower() in output.lower():

        return True


    return False
# ============================================================
# 最终安装结果统一验证
# ============================================================

def verify_install(
    device,
    package,
    baseline=None,
):
    """
    根据 verify_type 执行最终安装结果验证
    支持
        none
        file
        driver
        process
        command
        multi

    multi 模式配置哪些验证条件，就执行哪些条件        
    所有已配置条件必须全部成功   
    """

    strategy = resolve_install_strategy(
        package
    )


    print(
        "验证策略:",
        strategy
    )


    verify_type = strategy["verify"]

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
            "未配置验证条件",
        )

    # --------------------------------------------------------
    # file
    # --------------------------------------------------------

    if verify_type == "file":
        return verify_file_install(
            device,
            package,
            baseline,
        )

    # --------------------------------------------------------
    # driver
    # --------------------------------------------------------

    if verify_type == "driver":

        ok, message, driver_status = verify_driver_install(
            device,
            package,
            baseline,
        )

        return ok, message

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
                baseline,
            )

            results.append(
                (
                    "file",
                    ok,
                    message,
                    None,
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

            ok, message,driver_status = verify_driver_install(
                device,
                package,
                baseline,
            )

            results.append(
                (
                    "driver",
                    ok,
                    message,
                    driver_status,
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
                    None,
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
                    None,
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

        for verify_name, ok, message, driver_status in results:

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
                + "、".join(success),
            )

        # ----------------------------------------------------
        # 至少一个条件失败
        # ----------------------------------------------------

        return (
            False,
            "多条件验证失败；"
            + "、".join(failed),
        )

    # --------------------------------------------------------
    # 未知验证类型
    # --------------------------------------------------------

    return (
        False,
        f"未知验证类型: {verify_type}",
    )
# ============================================================
# 主执行流
# ============================================================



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
                "任务不存在",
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
        # 获取安装策略
        # ====================================================

        strategy = resolve_install_strategy(
            package
        )

        install_type = (
            strategy.get("install")
            or ""
        ).strip().lower()


        print(
            "execute_task 安装策略:",
            strategy
        )

        print(
            "execute_task 安装类型:",
            install_type
        )
        # ====================================================
        # 部署配置校验
        #
        # 在上传安装包之前检�?Package 配置
        # 配置错误时直接终止任务，避免上传安装包浪费时间      
        # # ====================================================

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
        # 安装前基线获取
        # 必须在安装程序启动之前获取安装前基线，否则安装程序启动后，安装前基线就不准确了      
        # ====================================================

        print(
            "获取安装前验证基线.."
        )
       
        baseline = capture_install_baseline(
            task_id,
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
        # ====================================================
        # 获取最终安装策略
        # ====================================================

        strategy = resolve_install_strategy(
            package
        )

        install_type = (
            strategy.get("install")
            or "gui"
        ).lower()


        print(
            "execute_task安装类型:",
            install_type
        )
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

        # ============================================================
        # 注册远程安装程序 PID
        # ============================================================

        if success:

            remote_pid = None

            if isinstance(result, dict):

                remote_pid = result.get(
                    "remote_pid"
                )

            if remote_pid:

                register_remote_pid(
                    task_id,
                    remote_pid
                )

                print(
                    "已注册远程安装程序PID:",
                    "task_id =",
                    task_id,
                    "remote_pid =",
                    remote_pid
                )

            else:

                print(
                    "警告：安装程序启动成功，"
                    "但没有获取到 remote_pid"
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

        strategy = resolve_install_strategy(
            package
        )

        install_type = (
            strategy.get("install")
            or "auto"
        ).lower()
        # ====================================================
        # 安装程序已经启动
        # ====================================================
        print(
            "当前实际安装模式:",
            install_type,
        )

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
        if not ok and msg == "CANCELLED":
            db = SessionLocal()
            try:
                task = db.query(DeploymentTask).filter(
                    DeploymentTask.id == task_id
                ).first()

                if task:
                    task.status = "cancelled"
                    task.progress = 0
                    task.current_step = "部署已取消"
                    task.message = "用户请求停止部署任务"

                db.commit()

                add_log(
                    task_id,
                    "部署任务已取消",
                    "WARNING",
                )

            finally:
                db.close()

            print("任务已取消", task_id)
            return False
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

            task.progress = 0

            task.message = str(
                msg
            )

            task.current_step = (
                "部署失败"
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
            package,
            baseline,
        )
        print("DEBUG verify_install 返回:")
        print("ok =", ok)
        print("msg =", msg)
        print(type(ok))
        print(
            "最终验证结果:",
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
        delete_install_baseline(
            task_id
        )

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
            task.progress = 0
            task.current_step = "部署异常失败"

            task.message = str(
                e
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
