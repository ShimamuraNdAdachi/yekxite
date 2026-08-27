from fastapi import APIRouter

from app.constant.url import TAG_URL

router = APIRouter(prefix=f"/{TAG_URL}", tags=["tag"])
