from passlib.context import CryptContext


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)



def hash_password(password):

    if isinstance(password, str):

        password = password.encode("utf-8")


    return pwd_context.hash(password)



def verify_password(
        password,
        password_hash
):

    return pwd_context.verify(
        password,
        password_hash
    )