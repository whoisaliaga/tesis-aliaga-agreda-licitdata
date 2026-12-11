# Endpoint reference

Every operation of the current API, grouped by resource. The authoritative, generated reference
with schemas lives in [reference.md](reference.md); this page is the map.

## Authentication — `/api/v1/auth`

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/login` | Email and password; returns the access token or an MFA challenge |
| POST | `/mfa/login` | Complete a login with the second factor |
| GET | `/mfa` | MFA status of the current account |
| POST | `/mfa/configurar` | Start enrolment, returns the provisioning URI |
| POST | `/mfa/confirmar` | Confirm enrolment with a code |
| POST | `/mfa/deshabilitar` | Disable MFA |
| POST | `/refresh` | Rotate the refresh token, return a new access token |
| POST | `/logout` | Revoke the current session |
| GET | `/sesiones` | List active sessions |
| DELETE | `/sesiones/{sesion_id}` | Revoke one session |
| POST | `/sesiones/revocar-otras` | Revoke every session but the current one |
| GET | `/politica-password` | Published password policy |
| POST | `/reset-password` | Complete a password recovery |

## Opportunities — `/api/v1/licitaciones`

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Paged, filtered search with relevance ranking |
| GET | `/seguidas` | The caller's followed tenders |
| GET | `/estadisticas-estado` | Counts per state for the KPI strip |
| GET | `/exportar` | Streamed CSV of the current filter |
| GET | `/{codigo}` | Full detail, including documents and bidders |
| PUT / DELETE | `/{codigo}/seguimiento` | Follow or unfollow |
| GET | `/{codigo}/oferentes` | Bidders of the process |
| POST | `/{codigo}/oferentes/sincronizar` | Fetch bidders on demand |
| GET | `/{codigo}/documentos` | Document metadata |
| POST | `/{codigo}/documentos` | Manually upload a document |
| POST | `/{codigo}/documentos/sincronizar` | Index the process documents on demand |
| GET | `/{codigo}/documentos/{documento_id}/archivo` | Stream the file |

## Present analysis — `/api/v1/analisis/presente`

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Recent analyses of the caller |
| POST | `/{codigo}` | Request an analysis (queues it) |
| GET | `/{codigo}` | Current analysis, with context and result |
| GET | `/{codigo}/progreso` | Lightweight polling of the state |
| POST | `/{codigo}/regenerar` | Discard and recompute |
| POST | `/{codigo}/revision` | Record a review decision |
| GET | `/{codigo}/revisiones` | Review trail |
| GET / PUT | `/{codigo}/preguntas` | Questions and answers of the analysis |
| GET | `/{codigo}/preguntas/historial` | Previous versions of an answer |
| GET | `/{codigo}/preguntas/exportar` | Export the Q&A as a document |

## Vigilance — `/api/v1/admin/vigilancia/criterios`

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Current scoring criteria |
| PUT | `/` | Replace them (validated) |

## Catalogues — `/api/v1/catalogos`

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Every catalogue in one call |
| GET | `/areas-negocio`, `/departamentos`, `/estados-licitacion`, `/monedas`, `/tipos-licitacion` | One catalogue each |

## Administration — `/api/v1/admin`

| Method | Path | Purpose |
| --- | --- | --- |
| GET / POST | `/usuarios` | List and create users |
| PATCH | `/usuarios/{id}/rol` | Change a role |
| PATCH | `/usuarios/{id}/estado` | Activate or deactivate |
| POST | `/usuarios/{id}/password` | Set a password |
| POST | `/usuarios/{id}/reset-link` | One-time recovery link |
| GET | `/actividad` | Activity log, filtered |
| GET | `/actividad/acciones` | Action codes grouped by category |
| GET | `/logs` | Authentication events |
| POST / GET | `/sincronizacion` | Trigger a sync, read its history |
| GET / PUT | `/configuracion-ia` | Provider, model and parameters |
| PUT / DELETE | `/configuracion-ia/claves/{proveedor}` | Set or delete a provider key |
| POST | `/configuracion-ia/probar` | Test the configured provider |

## Synchronization, notifications and profile

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/sincronizacion/ultima` | Last sync summary for the UI banner |
| GET | `/api/v1/notificaciones` | The caller's notifications |
| GET | `/api/v1/notificaciones/no-leidas/count` | Badge counter |
| POST | `/api/v1/notificaciones/{id}/leer` | Mark one read |
| POST | `/api/v1/notificaciones/leer-todas` | Mark all read |
| GET / PUT | `/api/v1/notificaciones/preferencias` | Alert preferences |
| GET / PATCH | `/api/v1/usuarios/me` | Profile |
| POST | `/api/v1/usuarios/me/password` | Change own password |
| GET / POST / DELETE | `/api/v1/usuarios/me/avatar` | Profile picture |

## Related sections

- [Authentication](authentication.md) for how a caller obtains and refreshes credentials.
- [Errors and pagination](errors-pagination.md) for the shared response conventions.
