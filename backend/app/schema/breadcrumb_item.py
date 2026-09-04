from pydantic import BaseModel, ConfigDict

from app.schema.encrypted_ID import SecretIDOut


class BreadcrumbItem(BaseModel):
    id: SecretIDOut
    name: str

    model_config = ConfigDict(from_attributes=True)
