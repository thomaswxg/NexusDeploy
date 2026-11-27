import subprocess
import os
import base64
import shlex
import re
from pathlib import Path

from app.runtime_paths import psexec_path


# ============================================================
# PsExec 路径
# ============================================================

PSEXEC_PATH = str(psexec_path())


# ============================================================
# 构造 PsExec 基础命令
# ============================================================

def build_psexec_command(
    ip,
    username,
    password,
    system=False
):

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

    if system:

        cmd.append(
            "-s"
        )

    return cmd


# ============================================================
# Windows 参数解析
#
# package.install_args 通常是字符串，例如：
#
# /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
#
# 或：
#
# "/DIR=C:\Program Files\Test"
#
# 这里不能直接使用 .split()
# ============================================================

def parse_windows_args(args):

    if args is None:
        return []

    if isinstance(args, (list, tuple)):

        return [
            str(x)
            for x in args
        ]

    args = str(args).strip()

    if not args:
        return []

    try:

        result = shlex.split(
            args,
            posix=False
        )

        cleaned = []

        for item in result:

            item = str(item)

            # shlex(posix=False)可能保留外层引号
            # 参数本身如果是：
            #
            # "/DIR=C:\Program Files\Test"
            #
            # 需要保留内部内容
            if (
                len(item) >= 2
                and
                item[0] == '"'
                and
                item[-1] == '"'
            ):

                item = item[1:-1]

            cleaned.append(item)

        return cleaned

    except Exception:

        # 如果解析失败，至少不要让整个部署崩溃
        return [
            args
        ]

def execute_remote_system_command(
    ip,
    username,
    password,
    command,
    wait=True
):
    """
    使用 PsExec SYSTEM 身份在远程 Windows 主机执行命令。

    用途：
    - 结束权限较高的远程安装程序
    - 执行 taskkill
    - 处理 GUI 安装程序产生的高权限子进程

    注意：
    普通 execute_remote_command() 不使用 -s。
    本函数专门使用 PsExec -s。
    """

    try:

        command = str(
            command
        ).strip()

        if not command:

            return {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": "远程 SYSTEM 命令为空",
                "output": ""
            }


        cmd = build_psexec_command(
            ip,
            username,
            password,
            system=True
        )


        cmd.extend(
            parse_windows_args(
                command
            )
        )


        print(
            "执行 PsExec SYSTEM 命令:"
        )

        print(
            format_command(
                cmd
            )
        )


        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )


        try:

            stdout, stderr = process.communicate(
                timeout=60
            )

        except subprocess.TimeoutExpired:

            process.kill()

            stdout, stderr = process.communicate()

            return {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": "PsExec SYSTEM 命令执行超时",
                "output": (
                    (stdout or "")
                    +
                    (stderr or "")
                )
            }


        output = (
            (stdout or "")
            +
            (stderr or "")
        ).strip()


        exit_code = process.returncode


        print(
            "PsExec SYSTEM 命令结果:"
        )

        print(
            output
        )

        print(
            "exit_code =",
            exit_code
        )


        success = (
            exit_code == 0
        )


        return {
            "success": success,
            "transport_success": True,
            "exit_code": exit_code,
            "message": (
                "SYSTEM 命令执行成功"
                if success
                else
                "SYSTEM 命令执行失败"
            ),
            "output": output
        }


    except Exception as e:

        print(
            "执行 PsExec SYSTEM 命令异常:",
            e
        )

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": str(e),
            "output": ""
        }
# ============================================================
# 拼接命令，仅用于日志显示
# ============================================================

def masked_command_items(cmd):

    safe_cmd = [
        str(item)
        for item in cmd
    ]

    for index, item in enumerate(safe_cmd[:-1]):

        if item.lower() in ("-p", "-password"):

            safe_cmd[index + 1] = "********"

    return safe_cmd


def format_command(cmd):

    try:

        return subprocess.list2cmdline(
            masked_command_items(cmd)
        )

    except Exception:

        return " ".join(masked_command_items(cmd))


# ============================================================
# 判断 PsExec 是否成功启动远程程序
# ============================================================

def is_psexec_started(output):

    output_lower = (
        output
        or
        ""
    ).lower()

    keywords = [
        "started on",
        "starting",
        "started"
    ]

    return any(
        keyword in output_lower
        for keyword in keywords
    )


# ============================================================
# 执行远程命令
# ============================================================

def execute_remote_command(
    ip,
    username,
    password,
    command,
    interactive=False,
    wait=True
):

    try:

        cmd = build_psexec_command(
            ip,
            username,
            password
        )

        # ----------------------------------------------------
        # 交互模式
        # ----------------------------------------------------

        if interactive:

            cmd.extend([
                "-i",
                "1"
            ])

        # ----------------------------------------------------
        # 不等待远程程序结束
        # ----------------------------------------------------

        if not wait:

            cmd.append("-d")

        command = str(
            command
        ).strip()

        if not command:

            return {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": "远程命令为空",
                "output": ""
            }

        # ----------------------------------------------------
        # 判断是否需要 cmd.exe
        # ----------------------------------------------------

        shell_keywords = [
            "cmd ",
            "cmd.exe",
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
            "where ",
            "sc ",
            "net ",
            "powershell ",
        ]

        need_shell = any(
            key in command.lower()
            for key in shell_keywords
        )

        if need_shell:

            cmd.extend([
                "cmd.exe",
                "/c",
                command
            ])

        else:

            if (
                command.startswith('"')
                and
                command.endswith('"')
            ):

                command = command[1:-1]

            cmd.append(
                command
            )

        print("执行PsExec:")
        print(
            format_command(cmd)
        )

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )


        timed_out = False

        try:

            stdout, stderr = process.communicate(
                timeout=120
            )

        except subprocess.TimeoutExpired:

            timed_out = True

            process.kill()

            stdout, stderr = process.communicate()


        class ProcessResult:

            def __init__(
                self,
                returncode,
                stdout,
                stderr
            ):
                self.returncode = returncode
                self.stdout = stdout
                self.stderr = stderr


        result = ProcessResult(
            process.returncode,
            stdout,
            stderr
        )


      

        output = (
            result.stdout
            +
            result.stderr
        )
        if timed_out:

            return {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": "PsExec 本机进程执行超时，远程执行结果未知",
                "output": output
            }
        print("================")
        print(output)
        print("================")

        exit_code = result.returncode

        output_lower = (
            output
            or
            ""
        ).lower()

        started = (
            "started on"
            in
            output_lower
        )

        starting = (
            "starting"
            in
            output_lower
        )

        # ----------------------------------------------------
        # wait=False
        #
        # 只判断远程程序是否启动
        # ----------------------------------------------------

        if not wait:

            if started or starting:

                return {
                    "success": True,
                    "transport_success": True,
                    "exit_code": 0,
                    "message": "远程程序启动成功",
                    "output": output
                }

            if exit_code == 0:

                return {
                    "success": True,
                    "transport_success": True,
                    "exit_code": 0,
                    "message": "远程命令启动成功",
                    "output": output
                }

            return {
                "success": False,
                "transport_success": False,
                "exit_code": exit_code,
                "message": "PsExec远程执行失败",
                "output": output
            }

        # ----------------------------------------------------
        # wait=True
        #
        # 命令已经执行完成
        # ----------------------------------------------------

        if exit_code == 0:

            return {
                "success": True,
                "transport_success": True,
                "exit_code": 0,
                "message": "远程执行成功",
                "output": output
            }

        # ----------------------------------------------------
        # 某些PsExec场景：
        #
        # 远程程序实际上启动了，
        # 但PsExec本地返回非0。
        # ----------------------------------------------------

        if started or starting:

            return {
                "success": False,
                "transport_success": True,
                "exit_code": exit_code,
                "message": "远程程序已启动，但返回非0退出码",
                "output": output
            }

        return {
            "success": False,
            "transport_success": False,
            "exit_code": exit_code,
            "message": "PsExec远程执行失败",
            "output": output
        }

    except subprocess.TimeoutExpired as e:

        output = ""

        if e.stdout:

            output += str(
                e.stdout
            )

        if e.stderr:

            output += str(
                e.stderr
            )

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": "远程执行超时",
            "output": output
        }

    except Exception as e:

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": str(e),
            "output": ""
        }


# ============================================================
# PowerShell远程执行
#
# 这里增加NexusDeploy自己的结果标记：
#
# __NEXUS_PS_RESULT__:OK
#
# __NEXUS_PS_RESULT__:FAIL
#
# 避免PsExec返回码不能准确反映PowerShell脚本exit的问题
# ============================================================

def execute_remote_powershell(
    ip,
    username,
    password,
    script,
    interactive=False,
    wait=True
):

    try:

        script = str(
            script
        )

        wrapper = f"""
$ErrorActionPreference = 'Stop'

try {{
    {script}

    Write-Output "__NEXUS_PS_RESULT__:OK"
}}
catch {{
    Write-Output "__NEXUS_PS_RESULT__:FAIL"
    Write-Output ("__NEXUS_PS_ERROR__:" + $_.Exception.Message)
    exit 1
}}
"""

        encoded_command = base64.b64encode(
            wrapper.encode("utf-16le")
        ).decode("ascii")

        cmd = build_psexec_command(
            ip,
            username,
            password
        )

        if interactive:

            cmd.extend([
                "-i",
                "1"
            ])

        if not wait:

            cmd.append("-d")

        cmd.extend([
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            encoded_command
        ])

        print(
            "执行PsExec PowerShell:"
        )

        print(
            format_command(cmd)
        )

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )


        timed_out = False

        try:

            stdout, stderr = process.communicate(
                timeout=120
            )

        except subprocess.TimeoutExpired:

            timed_out = True

            process.kill()

            stdout, stderr = process.communicate()



        class ProcessResult:

            def __init__(
                self,
                returncode,
                stdout,
                stderr
            ):
                self.returncode = returncode
                self.stdout = stdout
                self.stderr = stderr


        result = ProcessResult(
            process.returncode,
            stdout,
            stderr
        )

        output = (
            result.stdout
            +
            result.stderr
        )
        if timed_out:

            return {
                "success": False,
                "transport_success": False,
                "exit_code": -1,
                "message": "PsExec PowerShell 执行超时，远程执行结果未知",
                "output": output
            }
        print("================")
        print(output)
        print("================")

        output_upper = (
            output
            or
            ""
        ).upper()

        # ----------------------------------------------------
        # 判断PowerShell脚本本身执行结果
        # ----------------------------------------------------

        script_ok = (
            "__NEXUS_PS_RESULT__:OK"
            in
            output_upper
        )

        script_failed = (
            "__NEXUS_PS_RESULT__:FAIL"
            in
            output_upper
        )

        # ----------------------------------------------------
        # wait=True
        # ----------------------------------------------------

        if wait:

            if script_ok:

                return {
                    "success": True,
                    "transport_success": True,
                    "exit_code": 0,
                    "message": "PowerShell执行成功",
                    "output": output
                }


            if script_failed:

                return {
                    "success": False,
                    "transport_success": True,
                    "exit_code": 1,
                    "message": "PowerShell脚本执行失败",
                    "output": output
                }


            channel_ok = (
                result.returncode == 0
                or (
                    "powershell.exe exited on" in output.lower()
                    and "with error code 0" in output.lower()
                )
            )

            return {
                "success": False,
                "transport_success": channel_ok,
                "exit_code": result.returncode,
                "message": (
                    "PowerShell通道已执行，但没有返回结果标记"
                    if channel_ok
                    else "PowerShell没有返回结果"
                ),
                "output": output
            }
            # 没有结果标记
            #
            # 如果PsExec本身成功，则认为远程PowerShell通道成功，
            # 但脚本结果无法确认
           
        # ----------------------------------------------------
        # wait=False
        # ----------------------------------------------------

        if (
            result.returncode == 0
            or
            is_psexec_started(output)
        ):

            return {
                "success": True,
                "transport_success": True,
                "exit_code": 0,
                "message": "PowerShell启动成功",
                "output": output
            }

        return {
            "success": False,
            "transport_success": False,
            "exit_code": result.returncode,
            "message": "PowerShell启动失败",
            "output": output
        }

    except subprocess.TimeoutExpired as e:

        output = ""

        if e.stdout:

            output += str(
                e.stdout
            )

        if e.stderr:

            output += str(
                e.stderr
            )

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": "PowerShell远程执行超时",
            "output": output
        }

    except Exception as e:

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": str(e),
            "output": ""
        }


# ============================================================
# GUI程序启动
#
# 重要：
# install_command以前没有真正传递进去。
#
# 现在正式支持：
#
# start_remote_program(
#     ...,
#     "xxx.exe",
#     "/参数1 /参数2"
# )
# ============================================================

def start_remote_program(
    ip,
    username,
    password,
    program_path,
    install_command=""
):

    try:

        cmd = build_psexec_command(
            ip,
            username,
            password
        )

        # ====================================================
        # GUI必须进入用户Session
        # ====================================================

        cmd.extend([
            "-i",
            "1"
        ])

        # ====================================================
        # GUI安装启动后不等待PsExec
        # ====================================================

        cmd.append(
            "-d"
        )

        cmd.append(
            str(program_path)
        )

        # ====================================================
        # 安装参数
        # ====================================================

        args = parse_windows_args(
            install_command
        )

        if args:

            cmd.extend(
                args
            )

        print("执行PsExec GUI程序:")

        print(
            format_command(cmd)
        )

        print(
            "====== PsExec 参数明细 ======"
        )

        for i, item in enumerate(masked_command_items(cmd)):

            print(
                i,
                repr(item)
            )

        print(
            "=============================="
        )

        # ====================================================
        # 执行 PsExec
        # ====================================================

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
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

        # ====================================================
        # 提取远程程序 PID
        #
        # PsExec 输出示例：
        #
        # xxx.exe started on 192.0.2.10
        # with process ID 3928.
        #
        # 最终得到：
        #
        # remote_pid = 3928
        # ====================================================

        remote_pid = None

        pid_match = re.search(
            r"with process ID\s+(\d+)",
            output,
            re.IGNORECASE
        )

        if pid_match:

            remote_pid = int(
                pid_match.group(1)
            )

            print(
                "远程GUI程序 PID:",
                remote_pid
            )

        else:

            print(
                "警告：未能从PsExec输出中获取远程程序PID"
            )

        # ====================================================
        # 判断 PsExec 是否成功启动程序
        # ====================================================

        if (
            result.returncode == 0
            or
            is_psexec_started(output)
        ):

            return {
                "success": True,
                "transport_success": True,
                "exit_code": 0,
                "message": "GUI程序启动成功",

                # 新增
                "remote_pid": remote_pid,

                "output": output
            }

        # ====================================================
        # 启动失败
        # ====================================================

        return {
            "success": False,
            "transport_success": False,
            "exit_code": result.returncode,
            "message": "GUI程序启动失败",

            # 即使失败也保留PID
            "remote_pid": remote_pid,

            "output": output
        }

    # ========================================================
    # PsExec超时
    # ========================================================

    except subprocess.TimeoutExpired as e:

        output_parts = []

        for part in (e.stdout, e.stderr):

            if not part:
                continue

            if isinstance(part, bytes):
                part = part.decode(
                    "utf-8",
                    errors="replace"
                )

            output_parts.append(str(part))

        output = "\n".join(output_parts)

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": "GUI程序启动超时",
            "remote_pid": None,
            "output": output
        }

    # ========================================================
    # 其他异常
    # ========================================================

    except Exception as e:

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": str(e),
            "remote_pid": None,
            "output": ""
        }


# ============================================================
# 远程执行程序
#
# Silent安装使用这个函数
# ============================================================

def execute_remote_program(
    ip,
    username,
    password,
    program_path,
    program_args=None,
    wait=True,
    interactive=False
):

    try:

        cmd = build_psexec_command(
            ip,
            username,
            password
        )

        if interactive:

            cmd.extend([
                "-i",
                "1"
            ])

        if not wait:

            cmd.append(
                "-d"
            )

        cmd.append(
            str(program_path)
        )

        # ----------------------------------------------------
        # 参数
        # ----------------------------------------------------

        args = parse_windows_args(
            program_args
        )

        if args:

            cmd.extend(
                args
            )

        print(
            "执行PsExec程序:"
        )

        print(
            format_command(cmd)
        )

        print(
            "====== PsExec 参数明细 ======"
        )

        for i, item in enumerate(masked_command_items(cmd)):

            print(
                i,
                repr(item)
            )

        print(
            "=============================="
        )

        timeout_seconds = 600

        if wait:

            timeout_seconds = 600

        else:

            timeout_seconds = 60

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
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

        exit_code = result.returncode

        started = is_psexec_started(
            output
        )

        # ----------------------------------------------------
        # 不等待
        #
        # 只确认程序已经启动
        # ----------------------------------------------------

        if not wait:

            if (
                started
                or
                exit_code == 0
            ):

                return {
                    "success": True,
                    "transport_success": True,
                    "exit_code": 0,
                    "message": "远程程序启动成功",
                    "output": output
                }

            return {
                "success": False,
                "transport_success": False,
                "exit_code": exit_code,
                "message": "远程程序启动失败",
                "output": output
            }

        # ----------------------------------------------------
        # wait=True
        # ----------------------------------------------------

        if exit_code == 0:

            return {
                "success": True,
                "transport_success": True,
                "exit_code": 0,
                "message": "远程程序执行成功",
                "output": output
            }

        if started:

            return {
                "success": False,
                "transport_success": True,
                "exit_code": exit_code,
                "message": "远程程序已启动，但返回非0退出码",
                "output": output
            }

        return {
            "success": False,
            "transport_success": False,
            "exit_code": exit_code,
            "message": "PsExec远程程序执行失败",
            "output": output
        }

    except subprocess.TimeoutExpired as e:

        output = ""

        if e.stdout:

            output += str(
                e.stdout
            )

        if e.stderr:

            output += str(
                e.stderr
            )

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": "远程程序执行超时",
            "output": output
        }

    except Exception as e:

        return {
            "success": False,
            "transport_success": False,
            "exit_code": -1,
            "message": str(e),
            "output": ""
        }


# ============================================================
# 测试远程连接
# ============================================================

def test_remote_connection(
    ip,
    username,
    password
):

    return execute_remote_command(
        ip,
        username,
        password,
        "hostname",
        interactive=False,
        wait=True
    )
