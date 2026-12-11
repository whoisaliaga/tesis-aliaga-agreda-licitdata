# Notifications

Missing a bid deadline is the most costly mistake in public procurement, so
LicitData reminds each user of upcoming closing dates for the tenders they care
about. The `notificaciones` module (`backend/src/licitdata/modules/notificaciones/`)
implements in-app closing alerts; organisation-wide opportunity alerts through
Telegram are a separate mechanism described in
[Opportunity vigilance](opportunity-vigilance.md).

| Channel | Audience | Trigger | Module |
| --- | --- | --- | --- |
| In-app notification | Each user | A followed or participated tender closes in N days | `notificaciones` |
| Telegram message | One shared chat | Vigilance finds a promising open tender | `vigilancia` |

## Preferences

Each user can configure, through `GET` and `PUT /api/v1/notificaciones/preferencias`:

| Field | Allowed values | Default |
| --- | --- | --- |
| `diasAntes` | Any subset of `1`, `3`, `5`, `7`, `10` | `[5, 3, 1]` |
| `alcance` | `seguidas` (followed), `participadas` (participated), `ambas` (both) | `ambas` |
| `canal` | `in-app` | `in-app` |

`NotificacionesService.actualizar_preferencia()` deduplicates and sorts the days
in descending order and rejects any value outside the lists with a business-rule
error. Only the `in-app` channel is accepted; the column exists so that other
channels can be added without a schema change. Preferences are stored in
`preferencias_alerta_cierre` (one row per user, upserted). A user without a row
gets the defaults, both when reading the preference and when alerts are
generated.

## Alert generation

`generar_alertas()` is called by the ingestion worker as part of the daily cycle
(see [Workers and CLI](workers-and-cli.md)) and can be run manually with
`python -m licitdata.cli generar-alertas`.

```mermaid
flowchart TD
    A[For each active user<br/>with effective preferences] --> B[For each N in diasAntes]
    B --> C[Tenders that close exactly in N days<br/>in Bogota calendar,<br/>open, in scope]
    C --> D{INSERT alertas_cierre_enviadas<br/>ON CONFLICT DO NOTHING<br/>returned a row?}
    D -- no --> E[Already alerted: skip]
    D -- yes --> F[INSERT notificaciones<br/>title + message]
```

For a user, a number of days `N` and a scope, the repository selects tenders
that:

- are not deleted, not in state `105`/`106` and not cancelled;
- have a closing date whose **calendar date in Bogotá** equals today plus `N`;
- are followed by the user (scope `seguidas` or `ambas`) or participated by the
  organisation (scope `participadas` or `ambas`).

### Idempotency

Before creating a notification, the service inserts a row into
`alertas_cierre_enviadas` keyed by `(usuario_id, licitacion_id, dias_antes,
fecha_cierre_programada)` with `ON CONFLICT DO NOTHING RETURNING id`. Only when
the insert returns a row is the notification created. Consequences:

- running the generation several times on the same day creates each alert once;
- if the entity moves the closing date, the scheduled date in the key changes and
  the user is alerted again for the new date, which is the desired behaviour;
- the ledger is an audit trail of every reminder sent.

### Content

Notifications are short and actionable. The title is `Cierra en N días: <tender
name>` (singular for one day) with the name truncated to 150
characters, and the message is `El proceso <code> cierra en N días.` Each
notification stores the tender identifier and code, so the frontend can link to
the tender.

## Reading notifications

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/notificaciones?page=&pageSize=` | Page of notifications, newest first, with total and unread counts |
| `GET /api/v1/notificaciones/no-leidas/count` | Unread count for the bell badge |
| `POST /api/v1/notificaciones/{id}/leer` | Mark one as read (`204`); `404` if it does not belong to the user |
| `POST /api/v1/notificaciones/leer-todas` | Mark all as read; returns the number updated |

Every query filters by the authenticated user's identifier, so a user can neither
read nor modify another user's notifications. The list endpoint computes the
total and unread counts in a single aggregate (`count(*) FILTER (WHERE NOT
leida)`).

## Frontend integration

`frontend/src/features/notificaciones/` provides the bell in the application
header and the notifications page.

- `useNoLeidas()` polls the unread count every 60 seconds with TanStack Query.
- Marking one or all notifications as read invalidates every query under the
  `notificaciones` key, so the badge and the list refresh together.
- The preferences form uses `usePreferencias()` and `useGuardarPreferencias()`.

The frontend architecture is described in
[Frontend application](frontend-application.md).

## Limitations

- Alerts are generated once per daily cycle, so a tender that is followed after
  the cycle has run receives its "N days" reminder only if it is still N days away
  at the next cycle.
- Only in-app delivery is implemented for per-user alerts; there is no e-mail
  channel.
- Day choices are limited to a fixed list to keep the generation query simple and
  predictable.
