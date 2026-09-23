def resolve_install_strategy(package):
    """
    安装策略解析

    返回:

    {
        install: 安装方式
        wait: 等待方式
        verify: 验证方式
    }
    """

    install_strategy = (
        package.install_strategy
        or "auto"
    )

    wait_strategy = (
        package.wait_strategy
        or "auto"
    )

    verify_strategy = (
        package.verify_strategy
        or "none"
    )


    install_strategy = (
        install_strategy
        .strip()
        .lower()
    )

    wait_strategy = (
        wait_strategy
        .strip()
        .lower()
    )

    verify_strategy = (
        verify_strategy
        .strip()
        .lower()
    )


    allowed_install = {

        "auto",
        "silent",
        "gui",
       

    }


    allowed_wait = {

        "auto",
        "manual",
        "time",
        "process",
        "none",

    }


    allowed_verify = {

        "none",
        "file",
        "driver",
        "process",
        "command",
        "multi",
        "registry",

    }


    if install_strategy not in allowed_install:

        install_strategy = "auto"


    if wait_strategy not in allowed_wait:

        wait_strategy = "auto"


    if verify_strategy not in allowed_verify:

        verify_strategy = "none"



    return {

        "install": install_strategy,

        "wait": wait_strategy,

        "verify": verify_strategy,

    }