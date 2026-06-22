# Claude Usage — Watch Face para Garmin Forerunner 255 Music

Una cara de reloj de Garmin Connect IQ que muestra el **porcentaje de uso de tu
plan de Claude** como un número grande al centro, con la hora arriba y el texto
`CLAUDE` abajo.

```
        12:34          <- hora (System.getClockTime)
         11%           <- % de uso (viene del proxy via background)
       CLAUDE          <- caption
```

El reloj no habla con claude.ai directamente: pega a un **proxy propio** que
expone solo lo mínimo (`{"percent": N}`). Las credenciales viven únicamente en
el proxy, nunca en el reloj ni en el repositorio.

---

## Arquitectura

Tres procesos colaboran. El reloj y el proxy se comunican por HTTPS; dentro del
reloj, dos contextos aislados se pasan un único número vía `Application.Storage`.

```
  ┌─────────────────────── RELOJ (Connect IQ) ───────────────────────┐
  │                                                                   │
  │  Background service          Application.Storage      Watch face  │
  │  (único con red)             (canal entre procesos)   (sin red)   │
  │  ┌────────────────┐          ┌───────────────┐    ┌─────────────┐ │
  │  │ onTemporalEvent│          │ "percent": 11 │    │  onUpdate   │ │
  │  │   makeWebReq ──┼──┐    ┌──▶│               │───▶│  dibuja 11% │ │
  │  │   Background   │  │    │   └───────────────┘    └─────────────┘ │
  │  │   .exit(11) ───┼──┼────┘ (onBackgroundData lo guarda)           │
  │  └────────────────┘  │                                            │
  └──────────────────────┼────────────────────────────────────────────┘
                         │ HTTPS GET /usage
                         ▼
  ┌──────────────────────────────┐        ┌────────────────────────────┐
  │  proxy.py (Flask, local)     │ HTTPS  │  claude.ai                 │
  │  GET /usage → {"percent":N}  │───────▶│  /api/organizations/ID/    │
  │  cookie en .env (secreto)    │  cookie│  usage                     │
  └──────────────────────────────┘        └────────────────────────────┘
```

**¿Por qué esta forma?** Dos límites de Connect IQ la imponen:

1. Un watch face **no puede hacer requests de red** por sí solo. Solo un
   *background service* (`System.ServiceDelegate`) puede llamar a
   `Communications.makeWebRequest`.
2. El background service y la vista son **procesos separados**: no comparten
   memoria. El único puente es `Application.Storage` (la vista lee, el callback
   de background escribe).

Garmin además exige **HTTPS con certificado válido** para las web requests, por
eso en desarrollo se antepone un túnel (`cloudflared`) delante del proxy local.

---

## Flujo de datos (paso a paso)

1. `Background.registerForTemporalEvent` programa un disparo cada **5 minutos**
   (mínimo permitido por Garmin).
2. Al dispararse, `BackgroundServiceDelegate.onTemporalEvent` lee la URL del
   proxy desde `Properties` y hace `makeWebRequest`.
3. El proxy consulta a claude.ai con la cookie, mapea el JSON a `0..100` y
   responde `{"percent": N}`.
4. `onReceive` recibe el JSON y llama `Background.exit(N)`, lo que termina el
   proceso de background y entrega `N` al foreground.
5. `ClaudeUsageApp.onBackgroundData` guarda `N` en `Application.Storage` y pide
   un redibujado.
6. `ClaudeUsageView.onUpdate` lee `Storage` y dibuja el número.

---

## Archivos y cómo se conectan

### Watch face (Monkey C)

| Archivo | Rol |
|---|---|
| `manifest.xml` | Declara el tipo (`watchface`), el producto (`fr255m`), permisos (`Communications`, `Background`) y el `minApiLevel`. |
| `monkey.jungle` | Archivo de build; apunta al manifest. |
| `source/ClaudeUsageApp.mc` | `AppBase`. Programa el background (`scheduleBackground`), provee el service delegate (`getServiceDelegate`) y recibe el dato (`onBackgroundData`). Vive en ambos contextos → anotada `(:background)`. |
| `source/BackgroundServiceDelegate.mc` | El único con red. `onTemporalEvent` lanza la request; `onReceive` la cierra con `Background.exit`. Anotada `(:background)`. |
| `source/ClaudeUsageView.mc` | El `WatchFace`. Solo dibuja hora, porcentaje (leído de `Storage`) y caption. Nunca toca la red. |
| `resources/strings/strings.xml` | Textos (nombre de la app, labels de settings). |
| `resources/drawables/` | `launcher_icon.png` (40×40) + su declaración. |
| `resources/settings/properties.xml` | Declara la propiedad `proxyUrl` (almacén de datos). |
| `resources/settings/settings.xml` | UI en Garmin Connect mobile para editar `proxyUrl` sin recompilar. |
| `generate_icon.py` | Genera el `launcher_icon.png` por código (PIL). |

**Cadena de la URL del proxy:** `settings.xml` (UI) → `properties.xml`
(propiedad `proxyUrl`) → `Application.Properties.getValue("proxyUrl")` en
`BackgroundServiceDelegate`. Configurable desde el móvil, sin recompilar.

**Canal del dato:** `Background.exit(N)` → `onBackgroundData` →
`Storage.setValue("percent", N)` → `Storage.getValue(...)` en la vista. La clave
`"percent"` está centralizada en `ClaudeUsageApp.STORAGE_PERCENT`.

### Proxy (Python)

| Archivo | Rol |
|---|---|
| `proxy.py` | Flask. `GET /usage` → `{"percent": N}`. Lee `CLAUDE_COOKIE` y `ORG_ID` desde `.env`. La función `map_usage_to_percent` traduce el JSON de claude.ai a `0..100`. |
| `.env.example` | Plantilla versionable de las variables (sin valores reales). |
| `.env` | Tus secretos reales. **Ignorado por git.** |
| `requirements.txt` | Dependencias del proxy. |

---

## Puesta en marcha

### 1. El proxy

```bash
pip install -r requirements.txt
cp .env.example .env          # luego edita .env y pega tu CLAUDE_COOKIE
python3 proxy.py              # escucha en http://localhost:8080
curl -s http://localhost:8080/usage   # -> {"percent": 11}
```

Obtén la cookie y el `ORG_ID` desde el navegador logueado en claude.ai
(DevTools → Network → header `Cookie` de cualquier request; el `ORG_ID` es el
UUID de la URL `.../organizations/<ID>/usage`).

Para probar el reloj **sin** claude.ai, pon `STUB_PERCENT=42` en `.env`: `/usage`
devolverá ese valor fijo sin necesidad de cookie.

### 2. El túnel HTTPS (el reloj exige TLS válido)

```bash
brew install cloudflared
cloudflared tunnel --url http://localhost:8080
# copia la URL https://....trycloudflare.com que imprime
```

### 3. El watch face

```bash
# build + simulador
monkeydo bin/claudeGarmin.prg fr255m       # o "Monkey C: Run" en VS Code
```

En el simulador: `Settings → Edit Persistent Storage → Application Settings`,
pon en **Proxy URL** la URL del túnel + `/usage`
(`https://....trycloudflare.com/usage`). Luego
`Simulation → Trigger Background Event` para forzar el ciclo sin esperar 5 min.

> Necesitas los **tres procesos vivos a la vez**: proxy, túnel y simulador.

---

## Seguridad

- **Ninguna credencial en el reloj ni en el repo.** La cookie vive solo en
  `.env`, que está en `.gitignore`.
- `developer_key` (clave privada de firma) también está en `.gitignore`.
- La ruta `/raw` (vuelca el payload completo de claude.ai) solo se habilita si
  defines `DEBUG` en el entorno; en producción responde 404.

## Riesgos conocidos

- **Cookies de Cloudflare (`cf_clearance`) rotan y van atadas a tu IP.** Si el
  proxy corre en una IP distinta a la del navegador donde sacaste la cookie,
  Cloudflare devuelve un challenge HTML (403) en vez de JSON. Corre el proxy
  desde el mismo equipo/red y re-extrae la cookie cuando caduque (horas/días).
  Cuando esto pasa, el reloj muestra `--` (conserva el último valor conocido).
- **Endpoint no oficial.** `claude.ai/api/.../usage` es interno; su forma puede
  cambiar. Por eso el mapeo está aislado en `map_usage_to_percent`.
- **El túnel `trycloudflare.com` es efímero**: la URL cambia en cada reinicio.
  Para uso permanente, usa un túnel con nombre o un dominio propio.
