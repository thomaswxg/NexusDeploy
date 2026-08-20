from fastapi import APIRouter
from fastapi import Depends

from sqlalchemy.orm import Session


from app.database.db import get_db

from app.models.device import Device



router = APIRouter()



@router.post("/devices")
def add_device(

    hostname:str,

    ip_address:str,

    admin_username:str,

    admin_password:str,

    remark:str="",

    db:Session=Depends(get_db)

):


    device = Device(

        hostname=hostname,

        ip_address=ip_address,

        admin_username=admin_username,

        admin_password=admin_password,

        remark=remark,

        status="unknown"

    )


    db.add(device)

    db.commit()

    db.refresh(device)



    return {

        "status":"success",

        "device_id":device.id,

        "hostname":device.hostname

    }