# Evidencias: cómo fijar enlaces y qué capturar

## Enlaces permanentes (`docs/03-controles.md`)

Los enlaces usan el marcador `COMMIT_SHA`. Tras subir el código, fíjalo al commit que lo contiene (PowerShell, en la raíz):

```powershell
$sha = git rev-parse HEAD
Get-ChildItem docs -Filter *.md | ForEach-Object { (Get-Content $_.FullName -Raw) -replace 'COMMIT_SHA', $sha | Set-Content $_.FullName -NoNewline -Encoding utf8 }
git commit -am "docs: fija los enlaces permanentes al commit $sha"
```

Abre dos o tres enlaces para comprobarlo. Si `main` se fusiona con *squash*, vuelve a fijarlos al commit de `main`.

## Capturas en `docs/evidencias/`

| Archivo | Check | Qué debe verse |
|---|---|---|
| `sonar-quality-gate.png` | 4 | Quality Gate en verde y hotspots revisados |
| `ruleset-main.png` | 5 | Reglas del ruleset de `main`, sin bypass |
| `production-aprobacion.png` | 5 | Aprobación del job `publicar` |
| `pr-aprobado.png` | 5 | PR aprobado por otro integrante |
| `ghcr-paquete.png` | 5 | Paquete en GHCR con el digest |
| `render-servicio.png` | 6 | Servicio con la imagen por digest y variables (sin valores) |
| `monitoreo-verde.png` | 7 | Ejecución del workflow Monitoreo en verde |
| `incidente-logs.png` | 7 | Logs con `login.fallido` y `login.bloqueado_rate_limit` |

No captures valores de secretos ni tokens.
