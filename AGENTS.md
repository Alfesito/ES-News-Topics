# Contexto para agentes de código

## Objetivo

Este repositorio recoge noticias de periódicos españoles, genera datos JSON para `elpanorama` y ofrece análisis comparativos asistidos por IA en `Objective View`. El frontend y este recolector son proyectos separados.

## Mapa del código

- `Newspapers/api_*.py`: extracción específica de cada medio.
- `Scraper/Base_Scraper.py`: comportamiento compartido de scraping.
- `Http_Client/` y `Utils/`: transporte HTTP y transformación de artículos.
- `scraper_cron_lv1.py`, `scraper_cron_lv2.py`: orquestadores de los distintos grupos de medios. Confirma la lista real antes de describirlos o modificarlos.
- `trends_scraper.py`, `analyze_news_tags.py`: tendencias y relaciones de etiquetas.
- `Objective View/app.py`: interfaz Streamlit; `utils_groq.py` y `utils_gemini.py` integran proveedores de IA.
- `news_json/`, `tags_json/`, `Objective View/analisis_historico.json`: datos persistentes/versionados.
- `news_api_app.py` y `Flask_App/`: prototipos Flask; no son la fuente que consume hoy el frontend.

## Comandos

Ejecuta desde la raíz para que funcionen las rutas relativas:

```bash
pip install -r requirements.txt
python scraper_cron_lv1.py
python scraper_cron_lv2.py
python trends_scraper.py
python analyze_news_tags.py
streamlit run "Objective View/app.py"
```

El análisis con Groq requiere `GROQ_API_KEY` en un `.env` local. No compartas ni confirmes el archivo `.env`.

## Criterios para cambios

- Lee la implementación y los datos actuales antes de confiar en comentarios o documentación antigua; algunos nombres y capacidades han cambiado.
- Mantén compatible el esquema generado por `Utils/Article_Utils.py` con los lectores de `elpanorama`. Cambios de contrato requieren actualizar y revisar ambos repositorios.
- Hay una diferencia actual que no debe perpetuarse por accidente: el productor usa `subtitle` e `image` como objeto `{ url, credits }`, mientras el frontend declara `subtitles` e `image` como texto (los datos mock usan `subtitles`). Propón una migración coordinada y compatible, no un cambio unilateral.
- Scrapers e integraciones de tendencias dependen de HTML y servicios externos; usa timeouts, errores explícitos y fallos aislados por fuente.
- No ejecutes una recolección completa para validar un cambio de código: puede sobrescribir JSON versionados. Prefiere comprobaciones pequeñas y fixtures locales.
- No agregues claves al código, prompts, logs o JSON.
- Describe las salidas de LLM como análisis o síntesis asistidos, no como objetividad garantizada. No inventes datos que no estén en las fuentes.
- Preserva datos existentes en JSON salvo que el cambio solicitado los modifique explícitamente.
