from app.database.db import SessionLocal
from app.database.models import DeployProfile



def save_profile(data):

    db = SessionLocal()


    profile = DeployProfile(

        name=data["name"],

        network=data["network"],

        username=data["username"],

        password=data["password"],

        drive=data["drive"],

        target_path=data["target_path"],

        command=data["command"]

    )


    db.add(profile)

    db.commit()

    db.refresh(profile)


    db.close()


    return profile
def get_profiles():

    db = SessionLocal()


    profiles = db.query(
        DeployProfile
    ).all()


    db.close()


    return profiles
get_profiles()