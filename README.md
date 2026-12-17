# boletin-tributario-congreso
## Boletín diario de proyectos de ley tributarios (Congreso del Perú)

La skill `.claude/skills/proyectos-ley-tributarios` consulta cada día los proyectos presentados en
Diputados y Senado, filtra los de materia tributaria (`scripts/keywords.txt`) y genera un boletín HTML.

```bash
python3 .claude/skills/proyectos-ley-tributarios/scripts/tributarios.py --dias 2
```

Fuente: servicio público del portal de Proposiciones Legislativas del Congreso.
