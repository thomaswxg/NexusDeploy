import os
import shutil
from datetime import datetime


UPLOAD_DIR = "uploads/packages"



def save_upload_file(upload_file):


    if not os.path.exists(UPLOAD_DIR):

        os.makedirs(
            UPLOAD_DIR
        )


    filename = upload_file.filename


    timestamp = datetime.now().strftime(
        "%Y%m%d%H%M%S"
    )


    new_filename = (
        timestamp
        +
        "_"
        +
        filename
    )


    file_path = os.path.join(
        UPLOAD_DIR,
        new_filename
    )


    with open(
        file_path,
        "wb"
    ) as buffer:


        shutil.copyfileobj(
            upload_file.file,
            buffer
        )


    file_size = os.path.getsize(
        file_path
    )


    return {

        "file_path": file_path,

        "file_size": file_size

    }