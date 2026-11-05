"""主密钥轮换工具：把 file_encryption 中旧版本的 wrapped DEK 重新包裹到当前写入版本。

典型轮换流程（详见 docs/zh/upload-flow.md「主密钥版本与轮换」）：

1. 在 ``E2EE_MASTER_KEYS`` 中同时保留旧 key 与新 key（例如 v1、v2），并配置
   ``encryption.master_key_version: 2``，滚动发布后端；
2. ``uv run python rewrap_dek.py --dry-run`` 确认所有旧记录都能用旧 key 解包；
3. ``uv run python rewrap_dek.py --batch-size 500`` 实际重包裹；
4. ``uv run python rewrap_dek.py --dry-run`` 确认没有旧版本残留；
5. 等待在途上传任务全部结束（或过期清理）后，才从 keyring 移除旧 key。

用法（在 backend/ 目录执行）::

    uv run python rewrap_dek.py --dry-run
    uv run python rewrap_dek.py --batch-size 500 --source-version 1

脚本按主键分批、每批独立提交，中断后重复执行即可续跑（已迁移记录不会再次命中）。
退出码：0 成功（含 dry-run）；1 存在无法迁移的记录；2 参数错误。
"""

import argparse
import json
import sys
from dataclasses import asdict

from sqlmodel import Session

from app.core.config import Config
from app.db.database import get_db_engine
from app.service.file_encryption_service import FileEncryptionService
from app.utils.encryption import master_key_versions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rewrap file_encryption DEKs to the current E2EE master key version.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只校验旧记录能否解包并统计，不写数据库",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="每批读取/提交的记录数（默认 500）",
    )
    parser.add_argument(
        "--source-version",
        type=int,
        default=None,
        help="只迁移指定版本的记录（默认迁移所有非当前版本）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="本次最多扫描多少条记录（灰度/熔断用；默认不限）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.batch_size < 1:
        print("error: --batch-size must be >= 1", file=sys.stderr)
        return 2
    if args.limit is not None and args.limit < 1:
        print("error: --limit must be >= 1", file=sys.stderr)
        return 2

    target_version = Config.encryption.master_key_version
    key_versions = master_key_versions()
    print(f"keyring master key versions : {sorted(key_versions)}")
    print(f"current write version       : {target_version}")

    if args.source_version is not None and args.source_version == target_version:
        print(
            f"error: --source-version ({args.source_version}) equals the current write "
            "version; nothing to rewrap",
            file=sys.stderr,
        )
        return 2
    if target_version not in key_versions:
        # Configuration 已校验，这里仅作防御：避免在错误 keyring 上运行迁移
        print(
            f"error: current write version {target_version} is not in the keyring "
            f"{sorted(key_versions)}",
            file=sys.stderr,
        )
        return 2

    engine = get_db_engine()
    with Session(engine) as session:
        service = FileEncryptionService(session)

        before = service.count_by_key_version()
        print(f"file_encryption by version  : {before}")

        result = service.rewrap_stale_keys(
            batch_size=args.batch_size,
            dry_run=args.dry_run,
            source_version=args.source_version,
            limit=args.limit,
        )

        after = service.count_by_key_version()
        if not args.dry_run:
            print(f"file_encryption by version  : {after}")

        report = asdict(result)
        report["before"] = before
        report["after"] = after
        report["failed_rows_are_retried_on_next_run"] = result.failed > 0
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))

    return 1 if result.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
