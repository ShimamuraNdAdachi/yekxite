import base64
import json
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

from alibabacloud_tea_openapi.models import Config as TeaConfig
from alibabacloud_sts20150401.client import Client as Sts20150401Client
from alibabacloud_sts20150401 import models as sts_20150401_models
import alibabacloud_oss_v2 as oss
from alibabacloud_oss_v2 import exceptions as oss_exceptions
from fastapi import status

from app.core.config import Config
from app.enum.storage_type import StorageType
from app.exception.errors import StorageAccessDeniedException
from app.utils.storage.oss.oss_sign import encode_oss_callback, hmacsha256
from app.constant.value.oss import X_OSS_SIGNATURE_VERSION
from app.constant.url import OSS_URL, CALLBACK_URL, API_URL, V1_URL, OSS_REQUEST_VERSION
from app.schema.response.multipart_upload import PartUrl
from app.schema.response.upload_signature import UploadSignature
from app.service.storage.base import DirectUploadBackend
from app.service.storage.oss.oss_callback_verify import OssCallbackVerifier
from app.core.logger import app_logger

access_key_id = Config.OSS_ACCESS_KEY_ID
access_key_secret = Config.OSS_ACCESS_KEY_SECRET
role_arn_for_oss_upload = Config.ROLE_ARN_FOR_OSS_UPLOAD
region = Config.OSS_REGION
bucket = Config.OSS_BUCKET
token_endpoint = Config.oss.security_token_endpoint
endpoint = Config.oss.service_endpoint
callback = Config.OSS_CALLBACK_URL
expiry = Config.oss.signature_expiry

oss_endpoint = f"{OSS_URL}-{region}.{endpoint}"
host = f"https://{bucket}.{oss_endpoint}"


def _unwrap_service_error(exc: oss_exceptions.OperationError) -> oss_exceptions.ServiceError | None:
    """取出 SDK 包装的 OSS 服务端错误；网络/客户端错误返回 None。"""
    error = exc.unwrap()
    return error if isinstance(error, oss_exceptions.ServiceError) else None


@contextmanager
def _translate_oss_errors(operation: str) -> Generator[None]:
    """把 OSS 的 403 AccessDenied 转成明确的业务异常。

    OSS 403 通常不是用户越权，而是后端 RAM 角色缺少对应 Action 的权限。
    直接抛原始 OperationError 只会得到一个没有上下文的 500；这里统一记录
    operation / request_id，并以 StorageAccessDeniedException 返回。
    """
    try:
        yield
    except oss_exceptions.OperationError as exc:
        service_error = _unwrap_service_error(exc)
        if service_error is not None and service_error.status_code == status.HTTP_403_FORBIDDEN:
            app_logger.error(
                f"OSS access denied: operation={operation}, code={service_error.code}, "
                f"request_id={service_error.request_id}, message={service_error.message}"
            )
            raise StorageAccessDeniedException(
                operation=operation,
                detail=(
                    f"OSS {operation} returned 403 {service_error.code} "
                    f"(request_id={service_error.request_id}); "
                    "check the OSS credentials and RAM policy granted to the backend role"
                ),
            ) from exc
        raise


class OssService(DirectUploadBackend):

    storage_type = StorageType.OSS

    def save(
            self,
            *,
            object_key: str,
            file_bytes: bytes | None = None,
            session=None,
    ) -> str:
        raise NotImplementedError("OSS do not support bytes persistent save")

    @staticmethod
    def _sdk_get_sts_credentials() -> dict:
        config = TeaConfig(
            access_key_id=access_key_id,
            access_key_secret=access_key_secret,
            endpoint=token_endpoint
        )
        role_session_name = 'role_session_name'
        sts_client = Sts20150401Client(config=config)
        assume_role_request = sts_20150401_models.AssumeRoleRequest(
            role_arn=role_arn_for_oss_upload,
            role_session_name=role_session_name
        )
        response = sts_client.assume_role(assume_role_request)
        app_logger.debug("fetched OSS STS credentials")
        return response.body.credentials.to_map()

    @staticmethod
    def get_oss_client_by_sts_credentials(sts_credentials: dict):
        credentials_provider = oss.credentials.StaticCredentialsProvider(
            access_key_id=sts_credentials['AccessKeyId'],
            access_key_secret=sts_credentials['AccessKeySecret'],
            security_token=sts_credentials['SecurityToken']
        )

        cfg = oss.config.load_default()
        cfg.credentials_provider = credentials_provider
        cfg.region = region
        cfg.endpoint = oss_endpoint

        return oss.Client(cfg)

    @staticmethod
    def _sdk_generate_signature(object_key: str) -> tuple[dict, datetime]:
        token_data = OssService._sdk_get_sts_credentials()

        sts_access_key_id = token_data['AccessKeyId']
        sts_access_key_secret = token_data['AccessKeySecret']
        security_token = token_data['SecurityToken']

        dt_obj = datetime.now(timezone.utc)
        exp_time = dt_obj + timedelta(seconds=expiry)

        dt_obj_1 = dt_obj.strftime('%Y%m%dT%H%M%S') + 'Z'
        dt_obj_2 = dt_obj.strftime('%Y%m%d')
        expiration_time = exp_time.strftime('%Y-%m-%dT%H:%M:%S.000Z')

        callback_params = {
            "callbackUrl": f"{callback}/{API_URL}/{V1_URL}/{CALLBACK_URL}",
            "callbackBody": f"bucket=${{bucket}}&object=${{object}}&etag=${{etag}}&size=${{size}}&md5=${{contentMd5}}",
            "callbackBodyType": "application/x-www-form-urlencoded"
        }
        encoded_callback = encode_oss_callback(callback_params)

        policy = {
            "expiration": expiration_time,
            "conditions": [
                {"x-oss-signature-version": X_OSS_SIGNATURE_VERSION},
                {"x-oss-credential": f"{sts_access_key_id}/{dt_obj_2}/{region}/{OSS_URL}/{OSS_REQUEST_VERSION}"},
                {"x-oss-security-token": security_token},
                {"x-oss-date": dt_obj_1},
                {"callback": encoded_callback},
                ["eq", "$key", object_key]
            ]
        }
        policy_str = json.dumps(policy).strip()

        policy_string_to_sign = base64.b64encode(policy_str.encode()).decode()

        date_key = hmacsha256(("aliyun_v4" + sts_access_key_secret).encode(), dt_obj_2)
        date_region_key = hmacsha256(date_key, region)
        date_region_service_key = hmacsha256(date_region_key, "oss")
        signing_key = hmacsha256(date_region_service_key, OSS_REQUEST_VERSION)

        result = hmacsha256(signing_key, policy_string_to_sign)
        signature = result.hex()

        data = {
            'policy': policy_string_to_sign,
            'x_oss_signature_version': X_OSS_SIGNATURE_VERSION,
            'x_oss_credential': f"{sts_access_key_id}/{dt_obj_2}/{region}/oss/{OSS_REQUEST_VERSION}",
            'x_oss_date': dt_obj_1,
            'x-oss-signature': signature,
            'host': host,
            'x-oss-security-token': security_token,
            'callback': encoded_callback,
            'key': object_key
        }

        return data, exp_time

    def create_upload_signature(self, object_key: str) -> UploadSignature:
        data, exp_time = self._sdk_generate_signature(object_key)

        return UploadSignature(
            upload_url=data['host'],
            method="POST",
            object_key=data['key'],
            expire_at=exp_time,
            strategy="form",
            form_data={
                "policy": data['policy'],
                "x-oss-signature-version": data['x_oss_signature_version'],
                "x-oss-credential": data['x_oss_credential'],
                "x-oss-date": data['x_oss_date'],
                "x-oss-signature": data['x-oss-signature'],
                "x-oss-security-token": data['x-oss-security-token'],
                'callback': data['callback']
            }
        )

    def build_uri(self, object_key: str) -> str:
        return f"{bucket}/{object_key}"

    def build_host(self) -> str:
        """对象存储访问域名（分片上传时作为对象的基地址返回）"""
        return host

    async def verify_callback(self, request) -> None:
        await OssCallbackVerifier().verify(request)

    def delete_object(self, object_key: str) -> None:
        app_logger.info(f"deleting OSS object: bucket={bucket}, key={object_key}")
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        with _translate_oss_errors("DeleteObject"):
            result = client.delete_object(oss.DeleteObjectRequest(
                bucket=bucket,
                key=object_key,
            ))

        if result.status_code != 204:
            raise RuntimeError(f"delete oss object failed, status code: {result.status_code}")

    def get_download_url(self, object_key: str, source: str | None = None):
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        # 下载的 bucket 以数据库 uri 中解析出的为准；未显式传入时回退到 env 配置
        target_bucket = source or bucket

        return client.presign(
            oss.GetObjectRequest(
                bucket=target_bucket,
                key=object_key,
            )
        )

    def object_exists(self, object_key: str) -> bool:
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        with _translate_oss_errors("GetObjectMeta"):
            return client.is_object_exist(
                bucket=bucket,
                key=object_key
            )

    def read_object_range(
            self,
            object_key: str,
            source: str | None,
            offset: int,
            length: int,
    ) -> bytes:
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        target_bucket = source or bucket
        with _translate_oss_errors("GetObject"):
            result = client.get_object(oss.GetObjectRequest(
                bucket=target_bucket,
                key=object_key,
                range_header=f"bytes={offset}-{offset + length - 1}",
            ))
        return result.body.read()

    # ------------------------------------------------------------------
    # 分片上传（加密上传用）
    # ------------------------------------------------------------------

    def initiate_multipart_upload(self, object_key: str) -> str:
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        with _translate_oss_errors("InitiateMultipartUpload"):
            result = client.initiate_multipart_upload(oss.InitiateMultipartUploadRequest(
                bucket=bucket,
                key=object_key,
            ))
        app_logger.info(f"initiated OSS multipart upload: key={object_key}, upload_id={result.upload_id}")
        return result.upload_id

    def presign_upload_part(
            self,
            object_key: str,
            upload_id: str,
            part_numbers: list[int],
    ) -> list[PartUrl]:
        """为指定分片号批量签发 PUT 预签名地址（客户端凭地址直传，无需在浏览器签名）。"""
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        part_urls: list[PartUrl] = []
        for part_number in part_numbers:
            presign_result = client.presign(oss.UploadPartRequest(
                bucket=bucket,
                key=object_key,
                upload_id=upload_id,
                part_number=part_number,
            ))
            part_urls.append(PartUrl(
                part_number=part_number,
                url=presign_result.url,
                method="PUT",
                headers=dict(presign_result.signed_headers or {}),
                expires_at=presign_result.expiration,
            ))
        return part_urls

    def list_parts(
            self,
            object_key: str,
            upload_id: str,
    ) -> list[tuple[int, str, int]]:
        """分页拉取已上传分片，返回服务端权威的 (part_number, etag, size)。"""
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        parts: list[tuple[int, str, int]] = []
        marker: int | None = None
        with _translate_oss_errors("ListParts"):
            while True:
                result = client.list_parts(oss.ListPartsRequest(
                    bucket=bucket,
                    key=object_key,
                    upload_id=upload_id,
                    max_parts=1000,
                    part_number_marker=marker,
                ))
                for part in result.parts or []:
                    parts.append((part.part_number, part.etag, part.size))
                if not result.is_truncated:
                    break
                marker = result.next_part_number_marker

        return parts

    def complete_multipart_upload(
            self,
            object_key: str,
            upload_id: str,
            parts: list[tuple[int, str]],
    ) -> None:
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        with _translate_oss_errors("CompleteMultipartUpload"):
            client.complete_multipart_upload(oss.CompleteMultipartUploadRequest(
                bucket=bucket,
                key=object_key,
                upload_id=upload_id,
                complete_multipart_upload=oss.CompleteMultipartUpload(
                    parts=[
                        oss.UploadPart(part_number=part_number, etag=etag)
                        for part_number, etag in parts
                    ]
                ),
            ))
        app_logger.info(f"completed OSS multipart upload: key={object_key}, upload_id={upload_id}")

    def abort_multipart_upload(self, object_key: str, upload_id: str) -> None:
        token_data = self._sdk_get_sts_credentials()
        client = self.get_oss_client_by_sts_credentials(token_data)

        with _translate_oss_errors("AbortMultipartUpload"):
            try:
                client.abort_multipart_upload(oss.AbortMultipartUploadRequest(
                    bucket=bucket,
                    key=object_key,
                    upload_id=upload_id,
                ))
            except oss_exceptions.OperationError as exc:
                service_error = _unwrap_service_error(exc)
                if service_error is not None and service_error.code == "NoSuchUpload":
                    # 幂等：upload 已经完成/中止，或 OSS 侧已过期清理，没有残片可回收
                    app_logger.info(
                        f"OSS multipart upload already gone, nothing to abort: "
                        f"key={object_key}, upload_id={upload_id}, "
                        f"request_id={service_error.request_id}"
                    )
                    return
                raise
        app_logger.info(f"aborted OSS multipart upload: key={object_key}, upload_id={upload_id}")
