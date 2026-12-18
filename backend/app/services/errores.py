"""Errores de negocio. main.py los convierte en respuestas HTTP con su código."""


class NegocioError(Exception):
    status_code = 400

    def __init__(self, mensaje: str, **extra: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.extra = extra


class SolicitudInvalidaError(NegocioError):
    status_code = 400


class NoEncontradoError(NegocioError):
    """También para recursos de otro cliente: 404 en vez de 403 para no revelar que existen."""

    status_code = 404


class ConflictoError(NegocioError):
    status_code = 409
