# Matriz de trazabilidad — MVP de scraping

Cada requisito funcional de `spec.md` tiene al menos una prueba determinista
local. Las pruebas se ejecutan sin llamadas a periódicos, GitHub, Playwright ni
proveedores LLM.

| RF | Pruebas deterministas | Criterio verificable |
|---|---|---|
| RF-1 | `test_mvp_tiene_nueve_fuentes_y_no_abc`, `test_los_nueve_adaptadores_entregan_todas_las_noticias`, `test_procesa_todas_las_urls_accesibles`, `test_comando_ejecutar_solicita_todas_las_fuentes`, `test_fuentes_lista_las_nueve` | Se ejecutan las nueve fuentes, todas sus URLs accesibles y ABC queda excluida. |
| RF-2 | `test_canonicaliza_variantes_y_rechaza_url_invalida`, `test_descarta_url_y_campos_esenciales_invalidos`, `test_aplica_valores_compatibles_sin_añadir_campos` | Una noticia sin URL canónica o sin un campo esencial se descarta; una completa se conserva. |
| RF-3 | `test_conserva_metadatos_y_tipos_del_contrato`, `test_aplica_valores_compatibles_sin_añadir_campos`, `test_guardado_conserva_contrato_json` | Los campos opcionales presentes se conservan y los ausentes usan valores compatibles sin renombrar el contrato. |
| RF-4 | `test_normaliza_tags_equivalentes_y_elimina_ruido`, `test_no_infiere_etiquetas_ausentes`, `test_no_infers_tags_from_title`, `test_explicit_tag_is_kept_without_inference` | Las etiquetas explícitas se normalizan y deduplican; no se infieren etiquetas nuevas. |
| RF-5 | `test_fuente_con_fallo_conserva_validas_y_marca_parcial`, `test_fuente_sin_resultados_es_fallida`, `test_los_nueve_adaptadores_clasifican_fallo_de_transporte`, `test_los_nueve_adaptadores_descartan_una_respuesta_invalida`, `test_coordinador_continua_con_las_fuentes_restantes` | Un fallo se aísla, no se reintenta y no impide procesar las demás fuentes. |
| RF-6 | `test_resultado_parcial_no_borra_historico`, `test_fuente_fallida_sin_noticias_conserva_el_historico`, `test_fallo_de_persistencia_conserva_datos_anteriores`, `test_fallo_al_crear_respaldo_conserva_datos_anteriores`, `test_historico_ilegible_no_se_sobrescribe` | Los datos anteriores se conservan ante resultados incompletos, fallos de persistencia o histórico ilegible. |
| RF-7 | `test_resumen_distingue_estados_y_motivos`, `test_resumen_fallido_cuando_todas_las_fuentes_fallan`, `test_resumen_muestra_nuevas_y_versiones` | El resumen en español muestra estados, motivos, descartes y recuentos. |
| RF-8 | `test_deduplica_dentro_de_una_misma_ejecucion`, `test_version_dentro_de_una_misma_ejecucion`, `test_distingue_cambios_de_cuerpo_y_subtitulo`, `test_cambios_no_determinantes_no_modifican_el_registro`, `test_nueva_version_conserva_anterior_y_registra_fecha_utc` | La URL identifica la noticia; cuerpo y subtítulo determinan las versiones. |
| RF-9 | `test_aplica_ventanas_de_siete_dias_y_24_horas`, `test_conserva_versiones_dentro_de_siete_dias_y_excluye_antiguas`, `test_excluye_registros_sin_fecha_valida_de_la_ventana` | Se conservan las versiones dentro de siete días y se excluyen las anteriores o sin fecha válida. |
| RF-10 | `test_aplica_ventanas_de_siete_dias_y_24_horas`, `test_ultimas_24_horas_incluye_nueva_y_version_actualizada` | La selección de 24 horas incluye noticias y versiones recientes y excluye las anteriores. |
| RF-11 | `test_comando_ejecutar_solicita_todas_las_fuentes`, `test_comando_ejecutar_una_fuente_solo_procesa_esa`, `test_ejecucion_de_una_fuente_conserva_datos_de_las_demas`, `test_bloqueo_impide_ejecucion_concurrente_sin_modificar_datos`, `test_ejecucion_no_interactiva_usa_el_mismo_contrato` | La ejecución completa, individual, concurrente y no interactiva usa el mismo contrato. |
| RF-12 | `test_conserva_metadatos_y_tipos_del_contrato`, `test_guardado_conserva_contrato_json`, `test_nueva_version_conserva_anterior_y_registra_fecha_utc`, `test_resumen_muestra_nuevas_y_versiones` | Las salidas y las nuevas versiones mantienen campos, tipos y estructura del JSON vigente. |

## Límites del MVP

- ABC no forma parte del registro activo ni de las pruebas de extracción.
- No se añaden dependencias: se usan las ya declaradas en `requirements.txt`
  (`requests`, `beautifulsoup4` y `unidecode`).
- La validación no ejecuta scraping real ni escribe en `news_json/`.
- Las pruebas usan fixtures locales y directorios temporales.
