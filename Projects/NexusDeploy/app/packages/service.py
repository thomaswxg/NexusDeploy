from app.database.db import SessionLocal

from app.packages.model import Package

from app.packages.storage import save_package_file




def add_package(data):

    db = SessionLocal()

    try:

        package = Package(

            # ==================================================
            # 基本信息
            # ==================================================

            name=data.get(
                "name",
                data.get("file_name", "")
            ),

            version=data.get(
                "version",
                ""
            ),

            file_name=data.get(
                "file_name",
                ""
            ),

            saved_name=data.get(
                "saved_name",
                ""
            ),

            file_path=data.get(
                "file_path",
                ""
            ),

            package_type=data.get(
                "package_type",
                "exe"
            ),

            # ==================================================
            # 安装配置
            # ==================================================

            install_type=data.get(
                "install_type",
                "GUI"
            ),

            install_strategy=data.get(
                "install_strategy",
                "auto"
            ),

            install_command=data.get(
                "install_command",
                ""
            ),

            install_args=data.get(
                "install_args",
                ""
            ),

            require_admin=data.get(
                "require_admin",
                1
            ),

            post_install_command=data.get(
                "post_install_command",
                ""
            ),

            # ==================================================
            # 安装完成等待
            # ==================================================

            wait_time=data.get(
                "wait_time",
                300
            ),

            install_wait_type=data.get(
                "install_wait_type",
                "time"
            ),

            wait_strategy=data.get(
                "wait_strategy",
                "manual"
            ),

            install_process=data.get(
                "install_process",
                ""
            ),

            # ==================================================
            # 安装结果验证
            # ==================================================

            verify_process=data.get(
                "verify_process",
                ""
            ),

            verify_file=data.get(
                "verify_file",
                ""
            ),

            verify_type=data.get(
                "verify_type",
                "file"
            ),

            verify_strategy=data.get(
                "verify_strategy",
                "file"
            ),

            verify_command=data.get(
                "verify_command",
                ""
            ),

            verify_driver=data.get(
                "verify_driver",
                ""
            ),

            log_file=data.get(
                "log_file",
                ""
            )

        )

        db.add(package)

        db.commit()

        db.refresh(package)

        return package

    finally:

        db.close()





def get_packages():

    db = SessionLocal()

    try:

        return (

            db.query(Package)

            .order_by(
                Package.id
            )

            .all()

        )


    finally:

        db.close()






def get_package(package_id):

    db = SessionLocal()

    try:

        return (

            db.query(Package)

            .filter(
                Package.id == package_id
            )

            .first()

        )


    finally:

        db.close()






def delete_package(package_id):

    db = SessionLocal()

    try:


        package = (

            db.query(Package)

            .filter(
                Package.id == package_id
            )

            .first()

        )


        if package is None:

            return False



        db.delete(package)

        db.commit()


        return True



    finally:

        db.close()
def update_package(package_id, data):

    db = SessionLocal()

    try:

        package = (
            db.query(Package)
            .filter(
                Package.id == package_id
            )
            .first()
        )

        if package is None:
            return None

        # ==================================================
        # 基本信息
        # ==================================================

        package.name = data.get(
            "name",
            package.name
        )

        package.version = data.get(
            "version",
            package.version
        )

        package.package_type = data.get(
            "package_type",
            package.package_type
        )

        # ==================================================
        # 安装配置
        # ==================================================

        package.install_type = data.get(
            "install_type",
            package.install_type
        )

        package.install_strategy = data.get(
            "install_strategy",
            package.install_strategy
        )

        package.install_command = data.get(
            "install_command",
            package.install_command
        )

        package.install_args = data.get(
            "install_args",
            package.install_args
        )

        package.require_admin = data.get(
            "require_admin",
            package.require_admin
        )

        package.post_install_command = data.get(
            "post_install_command",
            package.post_install_command
        )

        # ==================================================
        # 等待配置
        # ==================================================

        package.wait_time = data.get(
            "wait_time",
            package.wait_time
        )

        package.install_wait_type = data.get(
            "install_wait_type",
            package.install_wait_type
        )

        package.wait_strategy = data.get(
            "wait_strategy",
            package.wait_strategy
        )

        package.install_process = data.get(
            "install_process",
            package.install_process
        )

        # ==================================================
        # 验证配置
        # ==================================================

        package.verify_strategy = data.get(
            "verify_strategy",
            package.verify_strategy
        )

        package.verify_type = data.get(
            "verify_type",
            package.verify_type
        )

        package.verify_file = data.get(
            "verify_file",
            package.verify_file
        )

        package.verify_process = data.get(
            "verify_process",
            package.verify_process
        )

        package.verify_driver = data.get(
            "verify_driver",
            package.verify_driver
        )

        package.verify_command = data.get(
            "verify_command",
            package.verify_command
        )

        package.log_file = data.get(
            "log_file",
            package.log_file
        )

        db.commit()

        db.refresh(package)

        return package

    finally:

        db.close()