from app.database.db import SessionLocal

from app.packages.model import Package

from app.packages.storage import save_package_file




def add_package(data):

    db = SessionLocal()

    try:

        package = Package(

            name=data["file_name"],

           
            file_name=data["file_name"],

            saved_name=data.get(
                "saved_name"
            ),


            file_path=data["file_path"],

            install_type=data.get(
                            "install_type",
                            "GUI"
                        ),

            install_command=data.get(
                "install_command",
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