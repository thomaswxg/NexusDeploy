from fastapi import APIRouter
from fastapi import Depends

from sqlalchemy.orm import Session


from app.database.db import get_db

from app.models.user import User

from app.security.password import verify_password

from app.security.jwt import create_token



router = APIRouter()



@router.post("/login")
def login(

    username: str,

    password: str,

    db: Session = Depends(get_db)

):


    user = db.query(User).filter(

        User.username == username

    ).first()



    if not user:

        return {

            "status":"failed",

            "message":"用户不存在"

        }



    if not verify_password(

        password,

        user.password_hash

    ):

        return {

            "status":"failed",

            "message":"密码错误"

        }



    token = create_token(

        user.username

    )



    return {


        "status":"success",


        "username":

        user.username,


        "role":

        user.role,


        "token":

        token

    }