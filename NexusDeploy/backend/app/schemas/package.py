from datetime import datetime

from pydantic import BaseModel



class PackageBase(BaseModel):

    name: str

    version: str

    vendor: str | None = None

    system: str

    architecture: str | None = None

    package_type: str

    description: str | None = None



class PackageCreate(PackageBase):

    pass



class PackageResponse(PackageBase):

    id: int

    file_path: str | None = None

    file_size: int | None = None

    created_time: datetime


    class Config:

        from_attributes = True