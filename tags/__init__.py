"""Procesamiento independiente de tags de noticias."""

from tags.tag_mvp import (
    construir_diccionario_tags,
    normalizar_clave_tag,
    normalizar_tag,
    procesar_lote_tags,
    procesar_noticia_tags,
)

__all__ = [
    "construir_diccionario_tags",
    "normalizar_clave_tag",
    "normalizar_tag",
    "procesar_lote_tags",
    "procesar_noticia_tags",
]
