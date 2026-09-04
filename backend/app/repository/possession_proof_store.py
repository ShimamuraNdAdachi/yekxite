from app.entity.non_persistent.possession_proof import PossessionProof
from .repository import Repository


class PossessionProofStore(Repository[str, PossessionProof]):
    """秒传持有证明挑战内存存储"""


# 全局单例实例
possession_proof_repository = PossessionProofStore()
