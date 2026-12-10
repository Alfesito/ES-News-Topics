# Constitución del proyecto

1. **Stack mínimo:** no añadir dependencias, servicios o capas sin necesidad demostrable. `toon-format` se usa para generar una salida adicional sin pérdida; no se añade procesamiento.
2. **Spec y código:** toda funcionalidad debe estar documentada y toda spec aprobada debe reflejarse en código y tests.
3. **Lógica separada de interfaz:** scraping, análisis y persistencia no dependerán de Streamlit ni de componentes visuales.
4. **Tests obligatorios:** todo cambio funcional debe incluir pruebas deterministas y ejecutables sin red ni APIs externas.
5. **Persistencia protegida:** conservar esquemas y datos existentes; cualquier migración requiere compatibilidad y validación explícitas. Los JSON existentes permanecen; `data/noticias_24h.toon` es una salida derivada adicional que se sincroniza con `data/noticias_24h.json`, sin añadir, eliminar ni renombrar campos. Un fallo no debe reemplazar salidas anteriores por contenido parcial.
6. **Idioma único:** código, nombres públicos, documentación, logs y mensajes de error se escribirán en español.
