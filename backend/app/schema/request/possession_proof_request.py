from pydantic import BaseModel, ConfigDict


class PossessionProofRequest(BaseModel):
    challenge_token: str
    proof_hash: str

    model_config = ConfigDict(from_attributes=True)
