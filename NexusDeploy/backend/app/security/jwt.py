from datetime import datetime
from datetime import timedelta

from jose import jwt


SECRET_KEY = "NexusDeploy-2026-Secret"

ALGORITHM = "HS256"



def create_token(username):

    expire = datetime.utcnow() + timedelta(hours=8)


    payload = {

        "sub": username,

        "exp": expire

    }


    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )