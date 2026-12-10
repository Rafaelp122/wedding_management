from typing import Any

from django.conf import settings

from apps.core.exceptions import BusinessRuleViolation


class CloudflareR2StorageService:
    """
    Implementação concreta de StorageService usando Cloudflare R2/S3 via boto3.
    """

    def __init__(
        self,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        region_name: str = "us-east-1",
    ):
        """Inicializa o serviço com credenciais explícitas ou defaults."""
        self._endpoint_url = endpoint_url
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self.region_name = region_name

    @property
    def endpoint_url(self) -> str | None:
        """Obtém a URL do endpoint a partir do settings do Django ou inicialização."""
        return (
            self._endpoint_url
            or getattr(settings, "AWS_S3_ENDPOINT_URL", None)
            or getattr(settings, "R2_ENDPOINT_URL", None)
        )

    @property
    def access_key_id(self) -> str | None:
        """Obtém o ID da chave de acesso configurada."""
        return (
            self._access_key_id
            or getattr(settings, "AWS_ACCESS_KEY_ID", None)
            or getattr(settings, "R2_ACCESS_KEY_ID", None)
        )

    @property
    def secret_access_key(self) -> str | None:
        """Obtém a chave de acesso secreta configurada."""
        return (
            self._secret_access_key
            or getattr(settings, "AWS_SECRET_ACCESS_KEY", None)
            or getattr(settings, "R2_SECRET_ACCESS_KEY", None)
        )

    def _get_client(self, bucket: str) -> Any:
        """
        Obtém o cliente S3 configurado, validando as credenciais sob demanda.

        Raises:
            BusinessRuleViolation: Se a configuração do storage estiver incompleta.
        """
        if not all(
            [self.endpoint_url, self.access_key_id, self.secret_access_key, bucket]
        ):
            raise BusinessRuleViolation(
                detail="Configuração de storage R2/S3 incompleta no servidor.",
                code="storage_configuration_incomplete",
            )

        import boto3  # type: ignore[import-untyped]

        return boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region_name,
        )

    def generate_presigned_put_url(
        self, bucket: str, object_key: str, content_type: str, expires_in: int = 900
    ) -> str:
        """
        Gera uma URL pré-assinada para upload de um objeto no Cloudflare R2.

        Raises:
            BusinessRuleViolation: Se as credenciais ou o bucket não
                estiverem devidamente configurados no servidor.
        """
        s3_client = self._get_client(bucket)
        presigned_url: str = s3_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": bucket,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in,
        )
        return presigned_url

    def generate_presigned_get_url(
        self, bucket: str, object_key: str, expires_in: int = 900
    ) -> str:
        """
        Gera uma URL pré-assinada para download/leitura segura de um objeto via GET.

        Raises:
            BusinessRuleViolation: Se a configuração do storage estiver incompleta.
        """
        s3_client = self._get_client(bucket)
        presigned_url: str = s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": bucket,
                "Key": object_key,
            },
            ExpiresIn=expires_in,
        )
        return presigned_url

    def upload_bytes(
        self, bucket: str, object_key: str, data: bytes, content_type: str
    ) -> str:
        """
        Faz upload direto de uma sequência de bytes para o bucket de storage.

        Raises:
            BusinessRuleViolation: Se a configuração do storage estiver incompleta.
        """
        s3_client = self._get_client(bucket)
        s3_client.put_object(
            Bucket=bucket,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
        return object_key
