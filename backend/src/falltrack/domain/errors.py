"""Exceções próprias da aplicação.

Cada exceção carrega uma mensagem em português pronta para o usuário e um
código estável que a API usa para escolher o status HTTP. Detalhes técnicos
nunca entram na mensagem: vão para os logs.
"""

from __future__ import annotations


class DomainError(Exception):
    """Erro esperado, com mensagem segura para exibir ao usuário."""

    code = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidInputError(DomainError):
    """Parâmetro fora de faixa ou inconsistente."""

    code = "invalid_input"


class InsufficientDataError(DomainError):
    """Há poucos pontos para o cálculo pedido."""

    code = "insufficient_data"


class FitError(DomainError):
    """O ajuste numérico não convergiu."""

    code = "fit_failed"


class NotFoundError(DomainError):
    """Recurso inexistente ou inacessível para o usuário."""

    code = "not_found"


class ConflictError(DomainError):
    """Operação incompatível com o estado atual do recurso."""

    code = "conflict"


class PayloadTooLargeError(DomainError):
    """Arquivo acima do limite configurado."""

    code = "payload_too_large"


class UnsupportedMediaError(DomainError):
    """Arquivo que não é um vídeo aceito."""

    code = "unsupported_media"


class CapacityError(DomainError):
    """Limite de processamentos simultâneos atingido."""

    code = "capacity_exceeded"


class RateLimitedError(DomainError):
    """Requisições demais em pouco tempo."""

    code = "rate_limited"


class JobCancelledError(DomainError):
    """Processamento cancelado pelo usuário."""

    code = "cancelled"


class JobTimeoutError(DomainError):
    """Processamento excedeu o tempo máximo."""

    code = "timeout"


class DependencyMissingError(DomainError):
    """Ferramenta externa obrigatória (ffmpeg/ffprobe) não encontrada."""

    code = "dependency_missing"
