from app.database.db import SessionLocal

from app.devices.model import Device


def add_device(data):

    db = SessionLocal()

    try:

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

    finally:

        db.close()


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


def get_device(device_id):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(Device.id == device_id)
            .first()
        )

        return device

    finally:

        db.close()


def delete_device(device_id):

    db = SessionLocal()

    try:

        device = (
            db.query(Device)
            .filter(Device.id == device_id)
            .first()
        )

        if device is None:

            return False

        db.delete(device)

        db.commit()

        return True

    finally:

        db.close()
        
def update_device(device_id, data):


    db = SessionLocal()


    try:


        device = (
            db.query(Device)
            .filter(Device.id == device_id)
            .first()
        )


        if device is None:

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