# API Reference

> Generated from `backend/openapi.json` by `scripts/generar_referencia_api.py`. Do not edit by hand; run `make api-reference` after `make contract`.

API `LicitData API` version `1.0.0`: 76 operations. Conventions (authentication, errors, pagination, dates) are described in the [API guide](README.md).

Access levels: **Public** needs no token, **Session** needs a valid bearer token (every account is an analyst), **Admin** needs the `admin` or `superadmin` role, and **Session + rol de análisis** needs the analysis role: those routes publish the `403` that rejects a lower role.

## Authentication

| Method | Path | Access | Summary |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Public | Login |
| POST | `/api/v1/auth/logout` | Public | Logout |
| GET | `/api/v1/auth/mfa` | Session | Estado Mfa |
| POST | `/api/v1/auth/mfa/configurar` | Session | Configurar Mfa |
| POST | `/api/v1/auth/mfa/confirmar` | Session | Confirmar Mfa |
| POST | `/api/v1/auth/mfa/deshabilitar` | Session | Deshabilitar Mfa |
| POST | `/api/v1/auth/mfa/login` | Public | Mfa Login |
| GET | `/api/v1/auth/politica-password` | Public | Politica Password |
| POST | `/api/v1/auth/refresh` | Public | Refresh |
| POST | `/api/v1/auth/reset-password` | Public | Reset Password |
| GET | `/api/v1/auth/sesiones` | Session | Listar Sesiones |
| POST | `/api/v1/auth/sesiones/revocar-otras` | Session | Revocar Otras Sesiones |
| DELETE | `/api/v1/auth/sesiones/{sesion_id}` | Session | Revocar Sesion |

### POST `/api/v1/auth/login`

Request body: `application/json` as `LoginIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SesionOut or MfaRequiredOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/auth/logout`

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |

### GET `/api/v1/auth/mfa`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | MfaEstadoOut |

### POST `/api/v1/auth/mfa/configurar`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | MfaSetupOut |

### POST `/api/v1/auth/mfa/confirmar`

Request body: `application/json` as `MfaCodigoIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | MfaEstadoOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/auth/mfa/deshabilitar`

Request body: `application/json` as `MfaPasswordIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/auth/mfa/login`

Request body: `application/json` as `MfaLoginIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SesionOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/auth/politica-password`

Reglas de contraseña vigentes, públicas para que los formularios las muestren.

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PoliticaPasswordOut |

### POST `/api/v1/auth/refresh`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SesionOut |

### POST `/api/v1/auth/reset-password`

Request body: `application/json` as `ResetIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ResetOkOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/auth/sesiones`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of SesionActivaOut |

### POST `/api/v1/auth/sesiones/revocar-otras`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SesionesRevocadasOut |

### DELETE `/api/v1/auth/sesiones/{sesion_id}`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `sesion_id` | path | string (uuid) | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

## Users and profile

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/usuarios/me` | Session | Me |
| PATCH | `/api/v1/usuarios/me` | Session | Actualizar Perfil |
| GET | `/api/v1/usuarios/me/avatar` | Session | Ver Avatar |
| POST | `/api/v1/usuarios/me/avatar` | Session | Subir Avatar |
| DELETE | `/api/v1/usuarios/me/avatar` | Session | Quitar Avatar |
| POST | `/api/v1/usuarios/me/password` | Session | Cambiar Password |

### GET `/api/v1/usuarios/me`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |

### PATCH `/api/v1/usuarios/me`

Request body: `application/json` as `PerfilIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/usuarios/me/avatar`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | any |

### POST `/api/v1/usuarios/me/avatar`

Request body: `multipart/form-data` as `Body_subir_avatar_api_v1_usuarios_me_avatar_post` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### DELETE `/api/v1/usuarios/me/avatar`

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |

### POST `/api/v1/usuarios/me/password`

Request body: `application/json` as `CambioPasswordIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

## Administration

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/admin/actividad` | Admin | Listar Actividad |
| GET | `/api/v1/admin/actividad/acciones` | Admin | Listar Acciones |
| GET | `/api/v1/admin/configuracion-ia` | Admin | Obtener |
| PUT | `/api/v1/admin/configuracion-ia` | Admin | Actualizar |
| PUT | `/api/v1/admin/configuracion-ia/claves/{proveedor}` | Admin | Guardar Clave |
| DELETE | `/api/v1/admin/configuracion-ia/claves/{proveedor}` | Admin | Borrar Clave |
| POST | `/api/v1/admin/configuracion-ia/probar` | Admin | Probar |
| GET | `/api/v1/admin/logs` | Admin | Listar Logs |
| GET | `/api/v1/admin/sincronizacion` | Admin | Historial |
| POST | `/api/v1/admin/sincronizacion` | Admin | Iniciar Sincronizacion |
| GET | `/api/v1/admin/usuarios` | Admin | Listar Usuarios |
| POST | `/api/v1/admin/usuarios` | Admin | Crear Usuario |
| PATCH | `/api/v1/admin/usuarios/{usuario_id}/estado` | Admin | Cambiar Estado |
| POST | `/api/v1/admin/usuarios/{usuario_id}/password` | Admin | Restablecer Password |
| POST | `/api/v1/admin/usuarios/{usuario_id}/reset-link` | Admin | Crear Reset Link |
| PATCH | `/api/v1/admin/usuarios/{usuario_id}/rol` | Admin | Cambiar Rol |
| GET | `/api/v1/admin/vigilancia/criterios` | Admin | Obtener |
| PUT | `/api/v1/admin/vigilancia/criterios` | Admin | Actualizar |

### GET `/api/v1/admin/actividad`

Actividad registrada, con filtros por usuario, acción y fecha.

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `usuario` | query | string | no |  |
| `accion` | query | string | no |  |
| `desde` | query | string (date-time) | no |  |
| `hasta` | query | string (date-time) | no |  |
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=50, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ActividadPaginaOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/admin/actividad/acciones`

Acciones que la aplicación registra, para el filtro de la interfaz.

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AccionesOut |

### GET `/api/v1/admin/configuracion-ia`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ConfiguracionIAOut |

### PUT `/api/v1/admin/configuracion-ia`

Request body: `application/json` as `ActualizarConfiguracionIAIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ConfiguracionIAOut |
| 422 | Validation Error | HTTPValidationError |

### PUT `/api/v1/admin/configuracion-ia/claves/{proveedor}`

Valida la key contra el proveedor y, si responde bien, la guarda cifrada.

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `proveedor` | path | string | yes |  |

Request body: `application/json` as `GuardarClaveIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ConfiguracionIAOut |
| 422 | Validation Error | HTTPValidationError |

### DELETE `/api/v1/admin/configuracion-ia/claves/{proveedor}`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `proveedor` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ConfiguracionIAOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/admin/configuracion-ia/probar`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PruebaIAOut |

### GET `/api/v1/admin/logs`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=50, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | EventosPaginaOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/admin/sincronizacion`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=20, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PaginaSincronizacionesOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/admin/sincronizacion`

Encola la sincronización; la ejecuta el worker de ingesta.

Request body: `application/json` as `IniciarSincronizacionIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 202 | Successful Response | SincronizacionOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/admin/usuarios`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `search` | query | string | no |  |
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=20, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuariosPaginaOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/admin/usuarios`

Request body: `application/json` as `CrearUsuarioIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### PATCH `/api/v1/admin/usuarios/{usuario_id}/estado`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `usuario_id` | path | string (uuid) | yes |  |

Request body: `application/json` as `EstadoIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/admin/usuarios/{usuario_id}/password`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `usuario_id` | path | string (uuid) | yes |  |

Request body: `application/json` as `ResetPasswordAdminIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/admin/usuarios/{usuario_id}/reset-link`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `usuario_id` | path | string (uuid) | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ResetLinkOut |
| 422 | Validation Error | HTTPValidationError |

### PATCH `/api/v1/admin/usuarios/{usuario_id}/rol`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `usuario_id` | path | string (uuid) | yes |  |

Request body: `application/json` as `RolIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UsuarioOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/admin/vigilancia/criterios`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CriteriosIO |

### PUT `/api/v1/admin/vigilancia/criterios`

Request body: `application/json` as `CriteriosIO` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CriteriosIO |
| 422 | Validation Error | HTTPValidationError |

## Catalogs

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/catalogos` | Session | Obtener Catalogos |
| GET | `/api/v1/catalogos/areas-negocio` | Session | Listar Areas |
| GET | `/api/v1/catalogos/departamentos` | Session | Listar Departamentos |
| GET | `/api/v1/catalogos/estados-licitacion` | Session | Listar Estados |
| GET | `/api/v1/catalogos/monedas` | Session | Listar Monedas |
| GET | `/api/v1/catalogos/tipos-licitacion` | Session | Listar Tipos |

### GET `/api/v1/catalogos`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CatalogosOut |

### GET `/api/v1/catalogos/areas-negocio`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of AreaNegocioOut |

### GET `/api/v1/catalogos/departamentos`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of DepartamentoOut |

### GET `/api/v1/catalogos/estados-licitacion`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of EstadoLicitacionOut |

### GET `/api/v1/catalogos/monedas`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of MonedaOut |

### GET `/api/v1/catalogos/tipos-licitacion`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of TipoLicitacionOut |

## Opportunities, documents and bidders

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/licitaciones` | Session | Listar |
| GET | `/api/v1/licitaciones/estadisticas-estado` | Session | Estadisticas Por Estado |
| GET | `/api/v1/licitaciones/exportar` | Session | Exportar |
| GET | `/api/v1/licitaciones/seguidas` | Session | Listar Seguidas |
| GET | `/api/v1/licitaciones/{codigo}` | Session | Detalle |
| GET | `/api/v1/licitaciones/{codigo}/documentos` | Session | Listar Documentos |
| POST | `/api/v1/licitaciones/{codigo}/documentos` | Session | Subir Documento |
| POST | `/api/v1/licitaciones/{codigo}/documentos/sincronizar` | Session | Sincronizar Documentos |
| GET | `/api/v1/licitaciones/{codigo}/documentos/{documento_id}/archivo` | Session | Descargar Documento |
| GET | `/api/v1/licitaciones/{codigo}/oferentes` | Session | Listar Oferentes |
| POST | `/api/v1/licitaciones/{codigo}/oferentes/sincronizar` | Session | Sincronizar Oferentes |
| PUT | `/api/v1/licitaciones/{codigo}/seguimiento` | Session | Seguir |
| DELETE | `/api/v1/licitaciones/{codigo}/seguimiento` | Session | Dejar De Seguir |

### GET `/api/v1/licitaciones`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=20, minimum=1, maximum=100 |
| `search` | query | string | no |  |
| `estado` | query | array of integer | no |  |
| `tipo` | query | string | no |  |
| `organismo` | query | string | no |  |
| `fechaDesde` | query | string (date) | no |  |
| `fechaHasta` | query | string (date) | no |  |
| `area` | query | integer | no |  |
| `sinClasificar` | query | boolean | no |  |
| `montoDesde` | query | number or string | no |  |
| `montoHasta` | query | number or string | no |  |
| `departamento` | query | string | no |  |
| `ciudad` | query | string | no |  |
| `conFechaCierre` | query | boolean | no |  |
| `oferentesDesde` | query | integer | no |  |
| `oferentesHasta` | query | integer | no |  |
| `sortBy` | query | string | no | default=fecha_publicacion |
| `sortDir` | query | string | no | default=desc |
| `soloSeguidas` | query | boolean | no | default=False |
| `soloAbiertas` | query | boolean | no | default=False |
| `soloEnCurso` | query | boolean | no | default=False |
| `respuestasDesde` | query | integer | no |  |
| `respuestasHasta` | query | integer | no |  |
| `soloParticipadas` | query | boolean | no | default=False |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PaginaLicitacionesOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/estadisticas-estado`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `area` | query | integer | no |  |
| `sinClasificar` | query | boolean | no |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of EstadoConteoOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/exportar`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `search` | query | string | no |  |
| `estado` | query | array of integer | no |  |
| `tipo` | query | string | no |  |
| `organismo` | query | string | no |  |
| `fechaDesde` | query | string (date) | no |  |
| `fechaHasta` | query | string (date) | no |  |
| `area` | query | integer | no |  |
| `sinClasificar` | query | boolean | no |  |
| `montoDesde` | query | number or string | no |  |
| `montoHasta` | query | number or string | no |  |
| `departamento` | query | string | no |  |
| `ciudad` | query | string | no |  |
| `conFechaCierre` | query | boolean | no |  |
| `oferentesDesde` | query | integer | no |  |
| `oferentesHasta` | query | integer | no |  |
| `respuestasDesde` | query | integer | no |  |
| `respuestasHasta` | query | integer | no |  |
| `sortBy` | query | string | no | default=fecha_publicacion |
| `sortDir` | query | string | no | default=desc |
| `soloSeguidas` | query | boolean | no | default=False |
| `soloAbiertas` | query | boolean | no | default=False |
| `soloEnCurso` | query | boolean | no | default=False |
| `soloParticipadas` | query | boolean | no | default=False |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | any |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/seguidas`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=20, minimum=1, maximum=100 |
| `search` | query | string | no |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PaginaLicitacionesOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/{codigo}`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | LicitacionDetalleOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/{codigo}/documentos`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DocumentosOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/licitaciones/{codigo}/documentos`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

Request body: `multipart/form-data` as `Body_subir_documento_api_v1_licitaciones__codigo__documentos_post` (required).

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | DocumentoOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/licitaciones/{codigo}/documentos/sincronizar`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 202 | Successful Response | SincronizacionDocumentosOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/{codigo}/documentos/{documento_id}/archivo`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |
| `documento_id` | path | integer | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | any |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/licitaciones/{codigo}/oferentes`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | OferentesOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/licitaciones/{codigo}/oferentes/sincronizar`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SincronizacionOferentesOut |
| 422 | Validation Error | HTTPValidationError |

### PUT `/api/v1/licitaciones/{codigo}/seguimiento`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

### DELETE `/api/v1/licitaciones/{codigo}/seguimiento`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

## Notifications

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/notificaciones` | Session | Listar |
| POST | `/api/v1/notificaciones/leer-todas` | Session | Marcar Todas |
| GET | `/api/v1/notificaciones/no-leidas/count` | Session | Contar No Leidas |
| GET | `/api/v1/notificaciones/preferencias` | Session | Obtener Preferencias |
| PUT | `/api/v1/notificaciones/preferencias` | Session | Actualizar Preferencias |
| POST | `/api/v1/notificaciones/{notificacion_id}/leer` | Session | Marcar Leida |

### GET `/api/v1/notificaciones`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `page` | query | integer | no | default=1, minimum=1 |
| `pageSize` | query | integer | no | default=20, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | NotificacionesOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/notificaciones/leer-todas`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | MarcarOut |

### GET `/api/v1/notificaciones/no-leidas/count`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | NoLeidasOut |

### GET `/api/v1/notificaciones/preferencias`

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PreferenciaOut |

### PUT `/api/v1/notificaciones/preferencias`

Request body: `application/json` as `PreferenciaIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PreferenciaOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/notificaciones/{notificacion_id}/leer`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `notificacion_id` | path | integer | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | - |
| 422 | Validation Error | HTTPValidationError |

## Present analysis

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/analisis/presente` | Session | Listar Analisis |
| GET | `/api/v1/analisis/presente/{codigo}` | Session | Obtener Analisis |
| POST | `/api/v1/analisis/presente/{codigo}` | Session + rol de análisis | Iniciar Analisis |
| GET | `/api/v1/analisis/presente/{codigo}/preguntas` | Session | Listar Preguntas |
| PUT | `/api/v1/analisis/presente/{codigo}/preguntas` | Session + rol de análisis | Responder Pregunta |
| GET | `/api/v1/analisis/presente/{codigo}/preguntas/exportar` | Session | Exportar Preguntas |
| GET | `/api/v1/analisis/presente/{codigo}/preguntas/historial` | Session + rol de análisis | Historial Preguntas |
| GET | `/api/v1/analisis/presente/{codigo}/progreso` | Session | Progreso Extraccion |
| POST | `/api/v1/analisis/presente/{codigo}/regenerar` | Session + rol de análisis | Regenerar Analisis |
| POST | `/api/v1/analisis/presente/{codigo}/revision` | Session + rol de análisis | Revisar Analisis |
| GET | `/api/v1/analisis/presente/{codigo}/revisiones` | Session | Historial Revisiones |

### GET `/api/v1/analisis/presente`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `limite` | query | integer | no | default=20, minimum=1, maximum=100 |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AnalisisListOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AnalisisOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/analisis/presente/{codigo}`

Encola el análisis de una licitación.

Encolar dispara una llamada al proveedor de IA, así que consume una unidad del
cupo del usuario: **20 regeneraciones por usuario y hora**, en ventana
deslizante (una ráfaga que cruza el límite de la ventana no recupera el cupo
entero). El cupo es por usuario, no por sesión ni por IP.

- Si el trabajo no llega a hacerse (la aplicación falla, o se reutiliza un
  análisis que ya está en cola), la unidad consumida se devuelve.
- `429` incluye la cabecera `Retry-After` con los segundos que faltan.
- Si Redis no responde, la cuota **falla cerrada**: el endpoint responde `503`
  en vez de servir la operación sin el límite. La métrica
  `analisis_cuota_degradada_total` hace visible el modo degradado y la alerta
  A16 lo vigila.

Exige el rol de análisis: un rol inferior recibe `403`.

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 202 | Successful Response | AnalisisInicioOut |
| 403 | El rol no permite iniciar el análisis | ErrorOut |
| 404 | La licitación no existe | ErrorOut |
| 429 | Se agotó el cupo de regeneraciones del usuario | ErrorOut |
| 503 | No se puede aplicar el cupo de regeneraciones | ErrorOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}/preguntas`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of PreguntaOut |
| 422 | Validation Error | HTTPValidationError |

### PUT `/api/v1/analisis/presente/{codigo}/preguntas`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

Request body: `application/json` as `RespuestaIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of PreguntaOut |
| 403 | El rol no permite responder las preguntas | ErrorOut |
| 404 | La licitación no existe | ErrorOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}/preguntas/exportar`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | any |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}/preguntas/historial`

Versiones anteriores de las respuestas.

Cada vez que un analista sobrescribe la respuesta de otro, o la borra, la
versión anterior queda registrada con su autor y su fecha.

Exige el mismo rol que la escritura de respuestas (`exigir_analisis`): el
historial es material de análisis (quién respondió qué y cuándo), no una
lectura general del proceso.

Alcance: `listar_preguntas` sigue siendo de lectura para cualquier
usuario autenticado (comportamiento preexistente, que este cambio no
toca) y el historial no expone ningún dato que las preguntas vigentes no
expongan: solo añade la metadata de la versión (`id` y `version`).

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of RespuestaHistorialOut |
| 403 | El rol no permite leer el historial | ErrorOut |
| 404 | La licitación no existe | ErrorOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}/progreso`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ProgresoOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/analisis/presente/{codigo}/regenerar`

Vuelve a encolar el análisis de una licitación.

Regenerar consume la misma cuota que encolar: 20 regeneraciones por usuario y
hora, en ventana deslizante, con `Retry-After` en el `429` y fallo cerrado (`503`)
cuando Redis no responde. El detalle está en `POST /{codigo}`.

Exige el rol de análisis: un rol inferior recibe `403`.

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 202 | Successful Response | AnalisisInicioOut |
| 403 | El rol no permite regenerar el análisis | ErrorOut |
| 404 | La licitación no existe | ErrorOut |
| 429 | Se agotó el cupo de regeneraciones del usuario | ErrorOut |
| 503 | No se puede aplicar el cupo de regeneraciones | ErrorOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/analisis/presente/{codigo}/revision`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

Request body: `application/json` as `RevisionIn` (required).

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AnalisisOut |
| 403 | El rol no permite revisar el análisis | ErrorOut |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/analisis/presente/{codigo}/revisiones`

| Parameter | In | Type | Required | Notes |
|---|---|---|---|---|
| `codigo` | path | string | yes |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of RevisionHistorialOut |
| 422 | Validation Error | HTTPValidationError |

## Synchronization

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/api/v1/sincronizacion/ultima` | Session | Ultima Sincronizacion |

### GET `/api/v1/sincronizacion/ultima`

Fin de la última sincronización exitosa, visible para cualquier usuario.

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |

## Health

| Method | Path | Access | Summary |
|---|---|---|---|
| GET | `/health` | Public | Health |
| GET | `/health/ready` | Public | Ready |

### GET `/health`

Liveness: la API responde.

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |

### GET `/health/ready`

Readiness: la API puede hablar con PostgreSQL.

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | any |
