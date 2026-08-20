from sqlalchemy.orm import Session


from app.database.db import SessionLocal
from app.models.user import User

from app.security.password import hash_password



def create_admin():


    db: Session = SessionLocal()


    username = "admin"

    password = "Nexus@2026"



    exists = db.query(User).filter(
        User.username == username
    ).first()



    if exists:

        print(
            "管理员已经存在"
        )

        return



    admin = User(

        username=username,

        password_hash=hash_password(password),

        role="admin"

    )


    db.add(admin)

    db.commit()


    print(
        "管理员创建成功"
    )


    print(
        "用户名:",
        username
    )

    print(
        "密码:",
        password
    )


if __name__ == "__main__":

    create_admin()