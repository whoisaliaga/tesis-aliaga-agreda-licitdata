# Glossary

Terms are grouped by domain. Spanish terms that appear in the user interface or
in code identifiers are kept in italics or code font with their English meaning.

## Public procurement

| Term | Definition |
| --- | --- |
| SECOP | *Sistema Electrónico de Contratación Pública*, the Colombian public e-procurement system |
| SECOP II | The transactional version of SECOP, where entities publish processes and receive offers; the data source of LicitData |
| SECOP Archivos | The official archive of SECOP process documents, published on `datos.gov.co` as one dataset per year range |
| *Licitación* / process / opportunity | A procurement process published by a public entity; the central entity of the system (`licitaciones` table and module) |
| *Entidad* / entity / *organismo* | The public body that runs the procurement process |
| NIT | *Número de Identificación Tributaria*, the Colombian tax identification number of a company or entity |
| *Modalidad* / procurement modality | The legal procedure type of a process (for example, public tender or minimum-amount contracting); catalog `tipos_licitacion` |
| *Estado* / process state | The publication or lifecycle state of a process; catalog `estados_licitacion`, identified by numeric codes |
| *Pliego* | The terms document of a process |
| *Oferente* / *proponente* / bidder | A company that submitted an offer to a process |
| *Adjudicatario* | The awarded bidder |
| *Respuestas* | Number of responses (offers) a process has received, as reported by SECOP |
| UT | *Unión temporal*, a temporary joint venture of bidders |
| *Consorcio* | Consortium |
| Department / *departamento* | First-level administrative division of Colombia, identified by its DANE code |
| DANE | Colombian national statistics department; source of the department codes |
| Business area / *área de negocio* | A grouping of processes by commercial area, used for filtering and vigilance |
| Company / *empresa* | The bidding company that operates LicitData; its NITs (`EMPRESA_NITS`) identify the processes where it has bid, and its service catalog is matched against opportunities |
| *Participamos* | Flag meaning the company has submitted an offer to the process |
| Followed process / *seguida* | A process a user marked with the star; it drives close-date alerts and is never removed by retention |

## Data and integration

| Term | Definition |
| --- | --- |
| `datos.gov.co` | The Colombian national open data portal |
| SODA | Socrata Open Data API, the query API of `datos.gov.co` |
| Dataset id | The four-by-four identifier of a dataset on `datos.gov.co`, for example `p6dx-8zbt` (processes) or `hgi6-6wh3` (bidders) |
| Synchronization / *sincronización* | A run of the ingestion that reads processes for a date window and inserts or updates them |
| Window / *ventana* | The date range queried in a synchronization |
| Backfill | A synchronization over a past date range, used to recover missed days |
| Retention | Periodic removal of closed processes older than `RETENCION_MESES` (24 months by default) that are neither followed nor marked as participated |
| Collection evidence / *evidencia de recopilación* | The record of each query made to a source during an analysis: source, dataset, query, rows returned, status and dataset update time |
| Manual upload / *origen manual* | A document uploaded by a user instead of retrieved from the official archive |
| OCR | Optical character recognition; applied to scanned PDF pages with Tesseract (`spa+eng`) |

## Analysis and AI

| Term | Definition |
| --- | --- |
| Present analysis / *análisis Presente* | The analysis profile of LicitData: an analysis of an open process to decide whether to bid |
| Analysis state | `pendiente` (queued), `recopilando` (collecting inputs), `analizando` (calling the AI), `listo` (ready), `error`, `sin_ia` (no AI configured) |
| Outdated / *desactualizado* | Flag set when the inputs of an analysis changed after it was produced (detected through an input hash) |
| Regeneration | Running an existing analysis again; limited by a per-user quota |
| Recommendation | The AI decision: `participar` (bid), `no_participar` (do not bid) or `analizar_mas` (analyze further), with a confidence from 0 to 100 |
| Human review / *revisión humana* | A record of a person's agreement with the AI (`de_acuerdo`, `parcial`, `en_desacuerdo`) and notes |
| Entity questions / *preguntas para la entidad* | Questions the AI suggests asking the contracting entity; users record answers, which are versioned |
| Service catalog / *catálogo de servicios* | The company's services, matched by keyword against process text to produce signals for the AI |
| Gaps / *faltantes* | Missing inputs that reduce the confidence of an analysis |
| Vigilance / *vigilancia* | The automatic screening of new opportunities: rules score each candidate, only the grey band reaches the AI, and selected opportunities are sent to Telegram |
| Grey band / *zona gris* | Vigilance scores between the lower and upper thresholds, which are delegated to the AI |
| LLM | Large language model |
| OpenAI-compatible | An HTTP API that follows the `/chat/completions` and `/models` conventions popularized by OpenAI |
| Prompt injection | Untrusted content (for example, text in a document) that attempts to alter the instructions given to the model |
| Prompt version | Identifier of the prompt used for a call, stored with token counts and latency for traceability |

## Security and operations

| Term | Definition |
| --- | --- |
| JWT | JSON Web Token; used for short-lived access tokens (15 minutes by default) |
| Refresh cookie | HTTP-only cookie (`licitdata_refresh`) holding a rotating refresh token (30 days by default) |
| TOTP / MFA | Time-based one-time password; the second authentication factor available to accounts |
| RBAC | Role-based access control; roles `analista`, `admin`, `superadmin` |
| Access audit / *auditoría* | Security events: logins, logouts, failures, password changes and recovery, MFA, AI key changes (retained 365 days by default) |
| Activity log / *actividad* | What each user did inside the platform (retained 180 days by default) |
| Rate limiting | Limits on login, refresh, password reset and MFA attempts, shared through Redis |
| `SECRETS_KEY` | Server-side master key used to encrypt AI provider keys stored in the database |
| RPO / RTO | Recovery point objective / recovery time objective |
| ADR | Architecture decision record |
| OpenAPI | Machine-readable description of the HTTP API |
| UTC / `America/Bogota` | Storage time zone / display time zone |
| ISMS | Information security management system (ISO/IEC 27001) |
| AIMS | AI management system (ISO/IEC 42001) |
