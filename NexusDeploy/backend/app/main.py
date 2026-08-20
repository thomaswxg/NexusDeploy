from fastapi import FastAPI

from app.database.db import Base
from app.database.db import engine


from app.models import user
from app.models import device
from app.models import package

from app.routers import auth
from app.routers import device
from app.routers import package

# 创建数据库表

Base.metadata.create_all(
    bind=engine
)



app = FastAPI(

    title="NexusDeploy",

    version="1.0.0"

)



app.include_router(

    auth.router,

    prefix="/api"

)
app.include_router(
    device.router,
    prefix="/api"
)
app.include_router(
    package.router,
    prefix="/api"
)

@app.get("/")
def home():

    return {

        "project":
        "NexusDeploy",

        "status":
        "running"

    }