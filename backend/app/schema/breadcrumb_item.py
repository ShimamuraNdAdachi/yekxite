from pydantic import BaseModel, ConfigDict

from app.schema.encrypted_ID import SecretID


class BreadcrumbItem(BaseModel):
    id: SecretID
    name: str

    model_config = ConfigDict(from_attributes=True)
