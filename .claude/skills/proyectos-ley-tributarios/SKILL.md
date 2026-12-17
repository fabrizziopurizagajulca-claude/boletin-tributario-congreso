---
name: proyectos-ley-tributarios
description: Revisa cada día los proyectos de ley nuevos presentados en el Congreso (Perú) y filtra los de materia tributaria (impuestos, IGV, renta, SUNAT, aranceles, UIT, etc.). Genera una página HTML y/o un correo con el resumen diario. Úsala cuando el usuario pida "proyectos de ley tributarios de hoy", el boletín tributario legislativo o configurar su envío diario.
---

# Proyectos de ley tributarios (diario)

## Flujo
1. Ejecutar `python3 scripts/tributarios.py --fecha hoy` (por defecto ayer y hoy).
   - Descarga los proyectos presentados desde el sistema de seguimiento del Congreso.
   - Filtra por palabras clave tributarias (`scripts/keywords.txt`, editable).
   - Omite los ya reportados (estado en `~/.claude/state/proyectos-ley-tributarios.json`).
   - Escribe `salida/boletin-YYYY-MM-DD.html` y `salida/boletin.json`.
2. Entrega (según lo que el usuario haya elegido):
   - **Página**: publicar `salida/boletin-*.html` como artifact (publish_files) y dar el enlace.
   - **Correo**: `python3 scripts/tributarios.py --email destino@correo.com` con variables
     `SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS` (o enviar con el conector de Gmail si está conectado).
3. Programación diaria: crear una tarea programada (create_trigger) con cron, p. ej.
   `CRON_TZ=America/Lima 30 7 * * 1-5` que invoque esta skill.

## Notas
- Si no hay proyectos tributarios nuevos, el boletín lo dice explícitamente (no inventar).
- Siempre incluir número de proyecto, fecha, autor/grupo, sumilla y enlace oficial.
- La fuente es `FUENTE_URL` en el script; si el Congreso cambia su API, ajustar `fetch_proyectos()`.
