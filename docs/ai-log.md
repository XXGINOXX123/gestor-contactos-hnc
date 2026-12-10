# Bitácora de uso de IA

Solo eventos reales; nada inventado.

## Plantilla de entrada

Copia este bloque al final del archivo por cada evento real, en orden cronológico.

```markdown
### AAAA-MM-DD HH:MM — F<n>

- **Fecha/hora (Lima):**
- **Fase:**
- **Herramienta:** Claude Project | Claude Code
- **Qué pedí:** (resumen o enlace a spec)
- **Qué propuso la IA:**
- **Aceptado / Corregido / Descartado y por qué:**
- **Evidencia:** (comando + salida resumida)
- **Commit:** (hash)
```
## Entradas

### 2026-12-10 09:55 — F0

- **Fecha/hora (Lima):** 2026-12-10, 08:16–10:00
- **Fase:** F0 · Decisiones y repositorio base
- **Herramienta:** Claude Project (Opus) · Claude Code (VS Code, Git Bash)
- **Qué pedí:** a Claude Project, la síntesis del enunciado, las decisiones R1–R8, sesión, extras, cronograma y un prompt; a Claude Code, crear solo .gitignore, .env.example, CLAUDE.md, docs/ai-log.md y docs/specs/F0-decisiones.md, sin código ni commits.
- **Qué propuso la IA:** Claude Project propuso foto obligatoria (A), medios mínimos estrictos (≥1 teléfono y ≥1 correo), permitir teléfonos/correos repetidos en otro contacto y los extras E1 papelera, E2 tipo Cliente/Proveedor/Ambos y E3 bloqueo por intentos fallidos; los confirmé. Claude Code creó los 5 archivos y avisó de tres cosas: redactó por su cuenta las celdas "Por qué"/"Trade-off" de varias filas (mi bloque solo traía las de ADR-01, ADR-04 y R6); añadió 3 líneas que no pedí (cabecera en .env.example, instrucción en ai-log, cabecera en F0-decisiones); y la regla `env/` del .gitignore ignora cualquier carpeta llamada env en el repo.
- **Aceptado / Corregido / Descartado y por qué:**
  - Aceptado: las celdas redactadas por el agente, tras revisar fila por fila (en especial R1, R5, Sesión y E3), y las 3 líneas extra, porque aclaran el uso.
  - Aceptado sin cambios: la regla `env/`, porque el proyecto solo usa `.venv/` y no habrá carpetas llamadas env.
  - Corregido (mi plan): yo pensaba activar `PRAGMA foreign_keys=ON` a mano; Claude Project indicó que Django ya lo hace en SQLite. Pendiente de verificar con un test en F1.
  - Corregido (error de Claude Project): su prompt esperaba `exit=1` en `git check-ignore -v .env.example`; Claude Code explicó que con `-v` el patrón negado `!.env.example` devuelve 0. Además, el prompt usaba `$LASTEXITCODE` (PowerShell) y el agente ejecuta en Git Bash, así que se usó `$?`.
- **Evidencia:** `git check-ignore -v` → 7/7 rutas sensibles ignoradas; `git status --short` → `?? .env.example`; `git check-ignore -q .env.example` → exit=1; `git ls-remote origin` → vacío.
- **Commit:** `chore: inicializa repositorio con reglas del agente, decisiones F0 y plantilla de ai-log` (el hash se anotará en la entrada F1)