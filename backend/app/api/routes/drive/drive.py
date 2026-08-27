from fastapi import APIRouter

from app.constant.url import DRIVE_URL
from app.api.routes.drive.file import file
from app.api.routes.drive.folder import folder

router = APIRouter(prefix=f"/{DRIVE_URL}", tags=["drive"])

router.include_router(file.router)
router.include_router(folder.router)
