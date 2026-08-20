from app.database.db import SessionLocal

from app.packages.model import Package



def add_package(data):

    db = SessionLocal()

    try:

        package = Package(

            name=data["name"],

            version=data.get("version"),

            file_name=data.get("file_name"),

            file_path=data.get("file_path"),

            file_size=data.get("file_size"),

            install_command=data.get(
                "install_command"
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

        packages = (

            db.query(Package)

            .order_by(
                Package.id
            )

            .all()

        )


        return packages


    finally:

        db.close()





def get_package(package_id):

    db = SessionLocal()

    try:

        package = (

            db.query(Package)

            .filter(
                Package.id == package_id
            )

            .first()

        )


        return package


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