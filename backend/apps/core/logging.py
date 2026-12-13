import logging
from contextvars import ContextVar, Token


_request_id_var: ContextVar[str] = ContextVar("request_id", default="system")


def get_request_id() -> str:
    """Retorna o identificador de requisição ativo no contexto atual."""
    return _request_id_var.get()


def set_request_id(request_id: str) -> Token[str]:
    """Define o request_id no ContextVar atual e retorna o token de restauração."""
    return _request_id_var.set(request_id)


def reset_request_id(token: Token[str]) -> None:
    """Restaura o valor anterior de request_id no ContextVar."""
    _request_id_var.reset(token)


class RequestIDFilter(logging.Filter):
    """
    Injeta a variável 'request_id' no record do logger.
    Se o log for gerado fora de uma requisição HTTP (ex: CRON ou Shell),
    assume o valor 'system'.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_var.get()
        return True


def mask_email(email: str) -> str:
    """Mascara e-mail para evitar vazamento de PII em logs de auditoria."""
    if not email or "@" not in email:
        return "***"
    name, domain = email.split("@", 1)
    if not name:
        return f"***@{domain}"
    if len(name) <= 2:
        masked_name = name[0] + "*"
    else:
        masked_name = name[0] + "*" * (len(name) - 2) + name[-1]
    return f"{masked_name}@{domain}"
