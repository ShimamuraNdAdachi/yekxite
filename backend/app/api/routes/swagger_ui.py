from fastapi.openapi.docs import get_swagger_ui_html
from fastapi import APIRouter
from starlette.staticfiles import StaticFiles

swagger_router = APIRouter()
swagger_router.mount("/swagger_static", StaticFiles(directory="swagger_static"), name="swagger_static")


@swagger_router.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Swagger UI(internal)",
        swagger_js_url="../../../swagger_static/swagger-ui-bundle.js",
        swagger_css_url="../../../swagger_static/swagger-ui.css"
    )
