from app.database.db import SessionLocal

from app.devices.model import Device

from sqlalchemy.exc import IntegrityError



# 根据IP查询设备
def get_device_by_ip(ip_address):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(
                Device.ip_address == ip_address
            )
            .first()
        )

        return device

    finally:

        db.close()



# 添加设备
def add_device(data):

    db = SessionLocal()

    try:

        # IP重复检查
        exists = (
            db.query(Device)
            .filter(
                Device.ip_address == data["ip_address"]
            )
            .first()
        )


        if exists:

            return None



        device = Device(

            hostname=data["hostname"],

            ip_address=data["ip_address"],

            username=data.get("username"),

            password=data.get("password"),

            drive=data.get("drive"),

            status="unknown",

            remark=data.get("remark")

        )


        db.add(device)

        db.commit()

        db.refresh(device)


        return device


    except IntegrityError:


        db.rollback()

        return None


    finally:

        db.close()



# 获取全部设备
def get_devices():

    db = SessionLocal()

    try:

        devices = (
            db.query(Device)
            .order_by(Device.id)
            .all()
        )

        return devices


    finally:

        db.close()



# 获取单个设备
def get_device(device_id):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(
                Device.id == device_id
            )
            .first()
        )

        return device


    finally:

        db.close()



# 删除设备
def delete_device(device_id):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(
                Device.id == device_id
            )
            .first()
        )


        if device is None:

            return False


        db.delete(device)

        db.commit()


        return True


    finally:

        db.close()



# 修改设备
def update_device(device_id, data):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(
                Device.id == device_id
            )
            .first()
        )


        if device is None:

            return False



        # 检查修改后的IP是否冲突

        exists = (
            db.query(Device)
            .filter(
                Device.ip_address == data["ip_address"],
                Device.id != device_id
            )
            .first()
        )


        if exists:

            return False



        device.hostname = data["hostname"]

        device.ip_address = data["ip_address"]

        device.username = data.get("username")

        device.password = data.get("password")

        device.drive = data.get("drive")

        device.remark = data.get("remark")



        db.commit()


        return True



    finally:

        db.close()
# 更新设备状态

def update_device_status(
        device_id,
        status
):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(
                Device.id == device_id
            )
            .first()
        )


        if device is None:

            return False


        device.status = status


        db.commit()


        return True


    finally:

        db.close()