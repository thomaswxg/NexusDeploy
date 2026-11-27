import os
import shutil

from datetime import datetime
from app.runtime_paths import package_dir


# 软件包存储目录
PACKAGE_DIR = str(package_dir())



def ensure_package_dir():

    if not os.path.exists(
        PACKAGE_DIR
    ):

        os.makedirs(
            PACKAGE_DIR
        )



def save_package_file(source_file):

    """
    保存上传的软件文件

    source_file:
        原始文件路径

    返回:
        文件信息
    """


    ensure_package_dir()


    filename = os.path.basename(
        source_file
    )


    timestamp = datetime.now().strftime(
        "%Y%m%d%H%M%S"
    )


    new_filename = (
        timestamp
        + "_"
        + filename
    )


    target_path = os.path.join(
        PACKAGE_DIR,
        new_filename
    )


    shutil.copy2(
        source_file,
        target_path
    )


    file_size = os.path.getsize(
        target_path
    )


    return {

        "file_name": filename,

        "saved_name": new_filename,

        "file_path": target_path,

        "file_size": file_size

    }
