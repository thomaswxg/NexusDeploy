def _get_package_value(package, new_name, old_name, default=None):
    """
    获取软件包策略配置。

    优先使用新的策略字段：
        install_strategy
        wait_strategy
        verify_strategy

    如果新字段没有配置，则兼容旧字段：
        install_type
        install_wait_type
        verify_type
    """

    # ========================================================
    # 1. 优先读取新字段
    # ========================================================

    value = getattr(
        package,
        new_name,
        None,
    )

    if value is not None:

        value = str(value).strip()

        if value:
            return value

    # ========================================================
    # 2. 新字段没有配置时，兼容旧字段
    # ========================================================

    value = getattr(
        package,
        old_name,
        None,
    )

    if value is not None:

        value = str(value).strip()

        if value:
            return value

    # ========================================================
    # 3. 最终使用默认值
    # ========================================================

    return default


def resolve_install_strategy(package):
    """
    统一解析软件安装策略。

    返回：

    {
        "install": "auto",
        "wait": "auto",
        "verify": "none",
    }

    ------------------------------------------------------------
    install
    ------------------------------------------------------------

    auto
        自动根据软件包配置决定安装方式。

    silent
        静默安装。

    gui
        GUI安装，需要用户与安装界面交互。

    command
        使用自定义安装命令。

    ------------------------------------------------------------
    wait
    ------------------------------------------------------------

    auto
        自动轮询安装完成条件。

    manual
        人工确认。

    time
        固定等待指定时间。

    process
        等待安装进程结束。

    none
        不进行等待。

    ------------------------------------------------------------
    verify
    ------------------------------------------------------------

    none
        不配置验证条件。

    file
        文件验证。

    driver
        驱动验证。

    process
        进程验证。

    command
        自定义命令验证。

    multi
        多条件验证。

    registry
        注册表验证。
    """

    # ========================================================
    # 1. 读取安装策略
    # ========================================================

    install_strategy = _get_package_value(
        package,
        "install_strategy",
        "install_type",
        "auto",
    )

    # ========================================================
    # 2. 读取等待策略
    # ========================================================

    wait_strategy = _get_package_value(
        package,
        "wait_strategy",
        "install_wait_type",
        "auto",
    )

    # ========================================================
    # 3. 读取验证策略
    # ========================================================

    verify_strategy = _get_package_value(
        package,
        "verify_strategy",
        "verify_type",
        "none",
    )

    # ========================================================
    # 4. 标准化
    # ========================================================

    install_strategy = (
        str(install_strategy)
        .strip()
        .lower()
    )

    wait_strategy = (
        str(wait_strategy)
        .strip()
        .lower()
    )

    verify_strategy = (
        str(verify_strategy)
        .strip()
        .lower()
    )

    # auto 模式继承旧安装类型字段。这样旧数据中的
    # install_strategy=auto + install_type=silent/gui/command
    # 可以继续按原意执行，而不是在配置校验阶段失败。
    if install_strategy == "auto":

        legacy_install_type = str(
            getattr(
                package,
                "install_type",
                "",
            )
            or ""
        ).strip().lower()

        if legacy_install_type in {
            "gui",
            "silent",
            "command",
        }:

            install_strategy = legacy_install_type

        else:

            install_strategy = "gui"

    # ========================================================
    # 5. 允许的安装方式
    # ========================================================

    allowed_install = {
        "auto",
        "silent",
        "gui",
        "command",
    }

    # ========================================================
    # 6. 允许的等待方式
    # ========================================================

    allowed_wait = {
        "auto",
        "manual",
        "time",
        "process",
        "none",
    }

    # ========================================================
    # 7. 允许的验证方式
    # ========================================================

    allowed_verify = {
        "none",
        "file",
        "driver",
        "process",
        "command",
        "multi",
        "registry",
    }

    # ========================================================
    # 8. 非法安装策略
    # ========================================================

    if install_strategy not in allowed_install:

        install_strategy = "auto"

    # ========================================================
    # 9. 非法等待策略
    # ========================================================

    if wait_strategy not in allowed_wait:

        wait_strategy = "auto"

    # ========================================================
    # 10. 非法验证策略
    # ========================================================

    if verify_strategy not in allowed_verify:

        verify_strategy = "none"

    # ========================================================
    # 11. GUI安装强制使用人工等待
    # ========================================================

    #if install_strategy == "gui":

    #    if not wait_strategy:
    #        wait_strategy = "manual"

    # ========================================================
    # 12. 返回统一策略
    # ========================================================

    return {
        "install": install_strategy,
        "wait": wait_strategy,
        "verify": verify_strategy,
    }
