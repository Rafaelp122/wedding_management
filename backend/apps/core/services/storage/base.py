from typing import Protocol


class StorageService(Protocol):
    """
    Protocolo definindo a interface para serviços de armazenamento de arquivos.
    """

    def generate_presigned_put_url(
        self, bucket: str, object_key: str, content_type: str, expires_in: int = 900
    ) -> str:
        """Gera uma URL pré-assinada para upload direto via PUT."""
        ...  # pragma: no cover

    def generate_presigned_get_url(
        self, bucket: str, object_key: str, expires_in: int = 900
    ) -> str:
        """Gera uma URL pré-assinada para download/leitura segura de um objeto via GET."""
        ...  # pragma: no cover

    def upload_bytes(
        self, bucket: str, object_key: str, data: bytes, content_type: str
    ) -> str:
        """Faz upload direto de uma sequência de bytes para o bucket de storage."""
        ...  # pragma: no cover
