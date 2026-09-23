import os
import shutil
import subprocess
import uuid


def connect_share(
        ip,
        username,
        password
):
    """
    连接 Windows 管理员共享 C$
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
        error = result.stderr.strip()

        if not error:
            error = result.stdout.strip()

        return False, error

    return True, "连接成功"


def disconnect_share(ip):
    """
    断开 Windows 管理员共享
    """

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


def _build_unc_path(ip, windows_path):
    """
    将：

        C:\\Temp\\test.exe

    转换为：

        \\\\192.168.116.128\\C$\\Temp\\test.exe
    """

    windows_path = os.path.normpath(windows_path)

    if len(windows_path) < 2 or windows_path[1] != ":":
        raise ValueError(
            f"目标路径必须是 Windows 绝对路径: {windows_path}"
        )

    drive = windows_path[0]

    relative_path = windows_path[2:].lstrip("\\/")

    return (
        f"\\\\{ip}\\{drive}$\\{relative_path}"
    )


def _check_source_file(source_file):
    """
    检查源文件是否存在、是否为文件、是否可以读取。
    """

    if not os.path.exists(source_file):
        return False, "源文件不存在"

    if not os.path.isfile(source_file):
        return False, "源路径不是文件"

    try:
        size = os.path.getsize(source_file)

        with open(source_file, "rb") as f:
            f.read(1)

        return True, size

    except PermissionError:
        return False, "源文件没有读取权限"

    except OSError as e:
        if getattr(e, "winerror", None) == 32:
            return False, "源文件正在被其他程序占用"

        return False, f"读取源文件失败: {e}"


def _check_target_file(target):
    """
    检查远程目标文件。

    返回：

        True, "不存在"
        True, "可写"
        False, "目标文件被占用"
    """

    if not os.path.exists(target):
        return True, "目标文件不存在"

    if not os.path.isfile(target):
        return False, "目标路径已经存在，但不是文件"

    try:
        # 尝试以读写方式打开。
        #
        # 如果远程 EXE 正被程序以独占方式使用，
        # Windows 通常会在这里返回 WinError 32。
        with open(target, "r+b") as f:
            f.read(1)

        return True, "目标文件可写"

    except PermissionError:
        return False, "目标文件没有写权限"

    except OSError as e:
        if getattr(e, "winerror", None) == 32:
            return False, "目标文件正在被其他程序占用"

        return False, f"检查目标文件失败: {e}"


def copy_file_to_share(
        ip,
        username,
        password,
        source_file,
        target_path
):
    """
    SMB 复制文件。

    source_file:
        本机源文件

    target_path:
        完整目标文件路径

    例如：

        source_file:
            uploads\\packages\\test.exe

        target_path:
            C:\\Temp\\test.exe
    """

    # ==========================================================
    # 1. 检查源文件
    # ==========================================================

    ok, result = _check_source_file(source_file)

    if not ok:
        return False, result

    source_size = result

    # ==========================================================
    # 2. 建立 SMB 连接
    # ==========================================================

    ok, msg = connect_share(
        ip,
        username,
        password
    )

    if not ok:
        return False, msg

    try:

        # ======================================================
        # 3. 转换 UNC 路径
        # ======================================================

        target = _build_unc_path(
            ip,
            target_path
        )

        target_dir = os.path.dirname(target)

        # ======================================================
        # 4. 创建目标目录
        # ======================================================

        os.makedirs(
            target_dir,
            exist_ok=True
        )

        # ======================================================
        # 5. 检查旧目标文件
        # ======================================================

        ok, target_msg = _check_target_file(target)

        if not ok:
            return False, (
                f"目标文件被占用，无法覆盖: "
                f"{target_path}"
            )

        # ======================================================
        # 6. 使用临时文件复制
        #
        # 例如：
        #
        # test.exe
        #
        # 临时复制为：
        #
        # test.exe.nexus_tmp_xxxxx
        # ======================================================

        temp_name = (
            os.path.basename(target)
            + ".nexus_tmp_"
            + uuid.uuid4().hex
        )

        temp_target = os.path.join(
            target_dir,
            temp_name
        )

        try:

            print(
                f"SMB复制:"
                f"\n  源文件: {source_file}"
                f"\n  目标文件: {target}"
                f"\n  临时文件: {temp_target}"
            )

            # ==================================================
            # 7. 复制到临时文件
            # ==================================================

            shutil.copyfile(
                source_file,
                temp_target
            )

            # ==================================================
            # 8. 检查复制后的文件大小
            # ==================================================

            copied_size = os.path.getsize(
                temp_target
            )

            if copied_size != source_size:

                return False, (
                    f"文件复制后大小不一致: "
                    f"源文件={source_size} "
                    f"目标文件={copied_size}"
                )

            # ==================================================
            # 9. 替换正式文件
            # ==================================================

            try:

                os.replace(
                    temp_target,
                    target
                )

            except OSError as e:

                if getattr(e, "winerror", None) == 32:

                    return False, (
                        f"目标文件正在被其他程序占用，"
                        f"无法替换: {target_path}"
                    )

                raise

            # ==================================================
            # 10. 最终验证
            # ==================================================

            if not os.path.exists(target):
                return False, "复制完成后找不到目标文件"

            final_size = os.path.getsize(
                target
            )

            if final_size != source_size:
                return False, (
                    f"最终文件大小不一致: "
                    f"源文件={source_size} "
                    f"目标文件={final_size}"
                )

            print(
                f"SMB复制成功: "
                f"{source_size} bytes"
            )

            return True, "文件复制成功"

        finally:

            # ==================================================
            # 11. 清理临时文件
            # ==================================================

            if os.path.exists(temp_target):

                try:
                    os.remove(temp_target)

                except Exception:
                    pass

    except Exception as e:

        if getattr(e, "winerror", None) == 32:

            return False, (
                f"文件被其他程序占用: {target_path}"
            )

        return False, str(e)

    finally:

        disconnect_share(ip)