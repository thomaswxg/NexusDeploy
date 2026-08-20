from fastapi import UploadFile
from fastapi import File

from app.package_manager.storage import save_upload_file
from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException

from sqlalchemy.orm import Session

from app.database.db import get_db

from app.models.package import Package

from app.schemas.package import PackageCreate
from app.schemas.package import PackageResponse



router = APIRouter(
    prefix="/packages",
    tags=["packages"]
)



# 获取软件列表

@router.get(
    "",
    response_model=list[PackageResponse]
)
def get_packages(
    db: Session = Depends(get_db)
):

    packages = db.query(
        Package
    ).all()


    return packages



# 创建软件

@router.post(
    "",
    response_model=PackageResponse
)
def create_package(
    package: PackageCreate,
    db: Session = Depends(get_db)
):


    new_package = Package(

        name=package.name,

        version=package.version,

        vendor=package.vendor,

        system=package.system,

        architecture=package.architecture,

        package_type=package.package_type,

        description=package.description

    )


    db.add(
        new_package
    )

    db.commit()

    db.refresh(
        new_package
    )


    return new_package



# 查询单个软件

@router.get(
    "/{package_id}",
    response_model=PackageResponse
)
def get_package(

    package_id:int,

    db:Session=Depends(get_db)

):

    package = db.query(
        Package
    ).filter(
        Package.id==package_id
    ).first()



    if not package:

        raise HTTPException(

            status_code=404,

            detail="Package not found"

        )


    return package



# 删除软件

@router.delete(
    "/{package_id}"
)
def delete_package(

    package_id:int,

    db:Session=Depends(get_db)

):

    package = db.query(
        Package
    ).filter(
        Package.id==package_id
    ).first()



    if not package:

        raise HTTPException(

            status_code=404,

            detail="Package not found"

        )


    db.delete(
        package
    )

    db.commit()



    return {

        "message":
        "Package deleted"

    }




@router.post(
    "/{package_id}/upload"
)
def upload_package_file(

    package_id:int,

    file:UploadFile = File(...),

    db:Session=Depends(get_db)

):


    package = db.query(
        Package
    ).filter(
        Package.id == package_id
    ).first()


    if not package:

        raise HTTPException(

            status_code=404,

            detail="Package not found"

        )


    result = save_upload_file(
        file
    )


    package.file_path = result["file_path"]

    package.file_size = result["file_size"]


    db.commit()


    db.refresh(
        package
    )


    return package