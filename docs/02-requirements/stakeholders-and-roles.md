# Stakeholders and roles

## Human actors

| Actor | Description | Goals |
| --- | --- | --- |
| Analyst | A member of the commercial team who evaluates opportunities | Find relevant processes, understand them quickly, decide whether to bid, keep track of deadlines |
| Bid manager | An analyst who coordinates a bid | Know requirements, risks and missing information; prepare questions for the entity; record the decision |
| Administrator | A trusted user who manages the platform day to day | Manage analyst accounts, review audit and activity, keep the data synchronized, choose the AI provider and model, tune vigilance |
| Super administrator | The highest-privilege user | Everything an administrator does, plus manage privileged accounts and load AI provider keys from the UI |
| Operator | Technical staff with access to the server | Install, configure, deploy, back up, restore and monitor the platform; run administrative commands |

Analysts and bid managers share the same role in the system (`analista`). The
distinction is organizational, not technical.

## External systems

| System | Interaction | Direction |
| --- | --- | --- |
| `datos.gov.co` (SODA API) | Processes (`p6dx-8zbt`), bidders (`hgi6-6wh3`) and document archive datasets | LicitData reads |
| SECOP document hosts | Download of indexed documents, restricted to HTTPS and an allow-list of domains (`DESCARGA_HOSTS_PERMITIDOS`: `secop.gov.co`, `datos.gov.co`, `colombia.gov.co`, `contratacion.gov.co`, `colombiacompra.gov.co`) | LicitData reads |
| AI provider | OpenAI-compatible `/chat/completions` for analysis and vigilance screening; `/models` or equivalent for connection tests | LicitData calls |
| Telegram Bot API | Vigilance messages to a configured chat (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`), disabled by default | LicitData sends |

## Role model

Roles are defined in `backend/src/licitdata/modules/identidad/domain/models.py`.

| Role | Rank | UI label | Description |
| --- | --- | --- | --- |
| `analista` | 0 | Analista | Base role. Every authenticated user is an analyst. There is no read-only role |
| `admin` | 1 | Admin | Privileged. Manages analysts and the platform configuration |
| `superadmin` | 2 | SuperAdmin | Privileged. Manages every account, including privileged ones, and AI keys |

Management rule (`Rol.puede_gestionar`): a `superadmin` can manage any account;
an `admin` can manage only non-privileged accounts (`analista`); an `analista`
cannot manage accounts. The frontend mirrors the rule in
`frontend/src/features/admin/roles.ts` (`rolesGestionables`) so it never offers
an action the server would reject, but the server is the authority.

## Permission matrix

| Capability | `analista` | `admin` | `superadmin` | Enforced in |
| --- | :---: | :---: | :---: | --- |
| Sign in, manage own profile, avatar, password, sessions, alert preferences |  |  |  | `identidad`, `notificaciones` |
| Read catalogs |  |  |  | `catalogos` (requires a session) |
| Search, view, follow, export processes |  |  |  | `licitaciones` |
| Fetch documents and bidders, upload documents |  |  |  | `documentos`, `ofertas` |
| Request, regenerate and review analyses; answer entity questions |  |  |  | `analisis` |
| Read own notifications |  |  |  | `notificaciones` |
| Create analysts, change their state, reset their password, generate recovery links | — |  |  | `identidad` (`router_admin.py`) |
| Create or manage `admin` and `superadmin` accounts | — | — |  | `identidad` (`Rol.puede_gestionar`) |
| View access audit and activity log | — |  |  | `identidad`, `auditoria` |
| Trigger and follow synchronizations | — |  |  | `ingesta` |
| Choose AI provider and model, test the connection | — |  |  | `configuracion_ia` |
| Load or remove AI provider keys from the UI | — | — |  | `configuracion_ia` (`_requiere_superadmin`) |
| Edit vigilance criteria | — |  |  | `vigilancia` |
| Administrative CLI (`crear-admin`, `sincronizar`, `backfill`, `retener`, `mfa-*`, …) | Server access only | | | `backend/src/licitdata/cli.py` |

The administration pages of the web application are behind a route guard that
admits only `admin` and `superadmin` (`frontend/src/shared/auth/RoleRoute.tsx`);
other users are redirected to **Licitaciones**. Each administrative API route
also checks the role on the server.

## Stakeholder concerns and how they are addressed

| Concern | Stakeholder | Addressed by |
| --- | --- | --- |
| "I must not miss a closing date" | Analyst | Close-date alerts at the days chosen in the profile; KPI strip "Seguidas"; closing badges (*Cierra hoy*, *Cierra mañana*, *Cierra en N días*) |
| "I cannot trust an AI that invents facts" | Analyst, bid manager | Mandatory citations to document and page; collection evidence; gaps listed explicitly; human review |
| "The AI bill must stay under control" | Administrator, sponsor | Shared analysis per process; 20 regenerations per user and hour; document download cap; vigilance rules-first with a daily model call cap |
| "A compromised admin session must not leak keys" | Super administrator | Only `superadmin` loads keys; keys stored encrypted with `SECRETS_KEY`; never returned by the API; `.env` keys take precedence and lock the UI |
| "We need to know who did what" | Administrator, auditor | Access audit (365 days) and activity log (180 days) |
| "The platform must keep running when one part fails" | Operator | Separate workers; explicit failure states; health checks; rate limiters with defined degradation; backups with restore test |
