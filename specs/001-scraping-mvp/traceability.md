# Matriz de trazabilidad — MVP de scraping

Cada requisito funcional de `spec.md` tiene al menos una prueba determinista
local. Las pruebas se ejecutan sin llamadas a periódicos, GitHub, Playwright ni
proveedores LLM.

| RF | Pruebas deterministas | Criterio verificable |
|---|---|---|
| RF-1 | `test_mvp_tiene_diez_fuentes_incluida_abc`, `test_los_diez_adaptadores_extraen_dos_noticias_de_la_lista`, `test_procesa_todas_las_urls_accesibles`, `test_comando_ejecutar_solicita_todas_las_fuentes`, `test_fuentes_lista_las_diez`, `test_abc_extrae_noticias` | Se ejecutan las diez fuentes, todas sus URLs accesibles y ABC queda incluida. |
| RF-2 | `test_canonicaliza_variantes_y_rechaza_url_invalida`, `test_descarta_url_y_campos_esenciales_invalidos`, `test_aplica_valores_compatibles_sin_añadir_campos` | Una noticia sin URL canónica o sin un campo esencial se descarta; una completa se conserva. |
| RF-3 | `test_conserva_metadatos_y_tipos_del_contrato`, `test_aplica_valores_compatibles_sin_añadir_campos`, `test_guardado_conserva_contrato_json`, `test_conserva_tildes_y_tipografia_espanola`, `test_conserva_tildes_y_tipografia_espanola_en_noticias` | Los campos opcionales presentes se conservan y los ausentes usan valores compatibles sin renombrar el contrato; tildes y tipografía española no se convierten a ASCII. |
| RF-4 | `test_scrapers_only_transport_explicit_tags`, `test_explicit_tag_is_kept_without_inference`, `test_tags_se_conservan_tal_como_aparecen`, `test_abc_conserva_etiquetas_originales`, `test_no_normaliza_etiquetas_en_ningun_scraper` | Las etiquetas explícitas se transportan sin normalización, filtrado, deduplicación, inferencia ni cambios de caja, espacios, puntuación o tipografía. |
| RF-5 | `test_fuente_con_fallo_conserva_validas_y_marca_parcial`, `test_fuente_sin_resultados_es_fallida`, `test_los_diez_adaptadores_clasifican_fallo_de_transporte`, `test_los_diez_adaptadores_descartan_una_respuesta_invalida`, `test_coordinador_continua_con_las_fuentes_restantes` | Un fallo se aísla, no se reintenta y no impide procesar las demás fuentes. |
| RF-6 | `test_resultado_parcial_no_borra_historico`, `test_fuente_fallida_sin_noticias_conserva_el_historico`, `test_fallo_de_persistencia_conserva_datos_anteriores`, `test_fallo_al_crear_respaldo_conserva_datos_anteriores`, `test_historico_ilegible_no_se_sobrescribe` | Los datos anteriores se conservan ante resultados incompletos, fallos de persistencia o histórico ilegible. |
| RF-7 | `test_resumen_distingue_estados_y_motivos`, `test_resumen_fallido_cuando_todas_las_fuentes_fallan`, `test_resumen_muestra_nuevas_y_versiones` | El resumen en español muestra estados, motivos, descartes y recuentos. |
| RF-8 | `test_deduplica_dentro_de_una_misma_ejecucion`, `test_version_dentro_de_una_misma_ejecucion`, `test_distingue_cambios_de_cuerpo_y_subtitulo`, `test_cambios_no_determinantes_no_modifican_el_registro`, `test_nueva_version_conserva_anterior_y_registra_fecha_utc` | La URL identifica la noticia; cuerpo y subtítulo determinan las versiones. |
| RF-9 | `test_aplica_ventana_de_24_horas`, `test_conserva_registros_detectados_hace_menos_de_24_horas`, `test_excluye_registros_detectados_hace_mas_de_24_horas`, `test_mantiene_limite_inclusivo_de_24_horas`, `test_conserva_versiones_dentro_de_24_horas_y_excluye_antiguas`, `test_excluye_registros_sin_fecha_valida_de_la_ventana`, `test_escribe_noticias_24h_json_con_historico_activo_de_24_horas` | Se conservan las versiones dentro de 24 horas y se excluyen las anteriores o sin fecha válida. |
| RF-10 | `test_seleccion_72h`, `test_no_excluye_noticias_recolectadas_despues_de_iniciar_ejecucion`, `test_escribe_noticias_72h_json_independiente_de_noticias_24h`, `test_noticias_72h_reutiliza_salida_anterior_cuando_noticias_24h_solo_tiene_24h`, `test_noticias_72h_permanece_72h_con_limite_inclusivo_y_fuera_de_limite` | La selección independiente de 72 horas incluye noticias y versiones recientes y excluye las anteriores. |
| RF-11 | `test_comando_ejecutar_solicita_todas_las_fuentes`, `test_comando_ejecutar_una_fuente_solo_procesa_esa`, `test_ejecucion_de_una_fuente_conserva_datos_de_las_demas`, `test_bloqueo_impide_ejecucion_concurrente_sin_modificar_datos`, `test_ejecucion_no_interactiva_usa_el_mismo_contrato` | La ejecución completa, individual, concurrente y no interactiva usa el mismo contrato. |
| RF-12 | `test_conserva_metadatos_y_tipos_del_contrato`, `test_guardado_conserva_contrato_json`, `test_nueva_version_conserva_anterior_y_registra_fecha_utc`, `test_resumen_muestra_nuevas_y_versiones`, `test_noticias_24h_json_y_toon_tienen_la_misma_informacion` | Las salidas y las nuevas versiones mantienen campos, tipos y estructura del JSON vigente; `.toon` no cambia schema. |
| RF-13 | `test_noticias_24h_json_y_toon_tienen_la_misma_informacion`, `test_scrape_all_regenera_noticias_24h_toon_y_conserva_json_72h`, `test_lista_vacia_sobrescribe_toon_anterior_y_genera_json_y_toon`, `test_scrape_all_actualiza_toon_cada_vez_que_actualiza_json_24h`, `test_fallo_al_escribir_toon_restaura_json_y_toon_anteriores`, `test_fallo_de_conversion_no_toca_salidas_anteriores`, `test_workflow_publica_noticias_24h_toon` | `noticias_24h.toon` contiene sin pérdida la misma lista que `noticias_24h.json`, se regenera con ella, no añade salida para `noticias_72h`, no pierde campos ni contenido y restaura salida anterior ante un fallo. |

## Límites del MVP

- ABC forma parte del registro activo y de las pruebas de extracción.
- No se añaden dependencias innecesarias: `requirements.txt` conserva
  `requests`, `beautifulsoup4`, `toon-format` y no incluye `unidecode`;
  `toon-format` se usa únicamente para la salida TOON derivada y verificada.
- La validación no ejecuta scraping real ni escribe en `data/`.
- Las pruebas usan fixtures locales y directorios temporales.
