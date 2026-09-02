from fastapi import APIRouter

from app.api.routes import user
from app.api.routes import article
from app.api.routes import auth
from app.api.routes import utils
from app.api.routes import callback
from app.api.routes import admin
from app.api.routes.drive import drive

from app.constant.url import API_URL, V1_URL

v1_router = APIRouter(prefix=f"/{V1_URL}", tags=["version"])
api_router = APIRouter(prefix=f"/{API_URL}", tags=["api"])

v1_router.include_router(user.router)
v1_router.include_router(article.router)
v1_router.include_router(auth.router)
v1_router.include_router(utils.router)
v1_router.include_router(drive.router)
v1_router.include_router(callback.router)
v1_router.include_router(admin.router)

# from app.api.routes import test
# v1_router.include_router(test.router)

api_router.include_router(v1_router)
