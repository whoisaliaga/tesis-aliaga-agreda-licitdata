# Home, opportunities and catalogs

## Inicio (home)

**Inicio** is the starting page after signing in. It contains:

- A greeting and the line "Estos son los procesos de SECOP II que requieren tu
  atención" (*these are the SECOP II processes that need your attention*).
- The **KPI strip**, four cards with live counters (see below). Selecting a card
  opens **Licitaciones** with that view applied.
- **Cierran pronto** (*closing soon*): the six open processes with the nearest
  closing date.
- **Mis seguidas** (*my followed processes*): six of the processes you follow.
- Shortcuts to **Notificaciones** and **Catálogos**.

Each list item shows the process name, the entity, the budget and, for open
processes, the closing badge. Selecting an item opens it in **Licitaciones**;
**Ver todo** (*see all*) opens the full list for that view.

### The KPI strip

| Card | Subtitle | Meaning |
| --- | --- | --- |
| **Abiertas** (*open*) | Cierre futuro | Non-cancelled processes whose closing date is today or later: you can still bid |
| **En curso** (*in progress*) | Activas últimos 30 días | Non-cancelled processes with some publication in the last 30 days; they may already be closed but show recent activity |
| **Seguidas** (*followed*) | Con alerta de cierre | The processes you follow with the star; they generate close-date alerts |
| **Con oferta propia** (*with our own offer*) | Ofertas presentadas por la empresa | Processes where the company has submitted an offer (this does not mean they were analyzed) |

The ⓘ icon on each card repeats these definitions.

## Licitaciones (processes)

**Licitaciones** is the list of SECOP II procurement processes kept up to date by
the daily synchronization. Under the title, the page shows when data was last
updated (for example, *Actualizado hace 3 h*). If the last synchronization is
older than 36 hours, the text turns orange with **Warning: Desactualizado**: some
processes may not be up to date; tell an administrator.

By default the list shows **open processes**, newest publication first, 20 per
page.

### Searching

Type in the search box and press `Enter` or select **Buscar**. Press `/` anywhere
on the page to jump to the box.

The search looks in the process **name, description, entity, code and reference**
and the entity's **NIT**. It:

- ignores accents and tolerates small typing errors;
- understands quoted phrases (`"mesa de servicio"`) and exclusions with a leading
  minus (`software -licencias`);
- does **not** search inside documents or bidders.

Matches are highlighted in the process name.

### Filters

Select **Filtros** to open the advanced filters. The badge on the button counts
the active filters.

| Filter | Description |
| --- | --- |
| **Estado** | One or more process states (from the catalog) |
| **Modalidad** | Procurement modality |
| **Departamento** | Colombian department |
| **Publicado desde / hasta** | Publication date range |
| **Monto desde / hasta** | Budget range |
| **Con cierre** | Only processes with a closing date |
| **Solo participadas** | Only processes where the company bid |
| **Mis seguidas** | Only processes you follow |
| **Área de negocio** | Business area |
| **Ciudad** | City (free text) |
| **Respuestas desde / hasta** | Number of responses received |

Active filters appear as **chips** under the search box. Close a chip (×) to
remove that filter, or select **Limpiar todo** / **Limpiar filtros** to return to
the defaults. The KPI strip above the list also applies its views.

Filters, sorting and page are part of the page address, so you can bookmark a
view or share the link with a colleague.

### The results table

| Column | Content |
| --- | --- |
| **Código** | SECOP process code |
| **Proceso** | Name (with highlighted matches), entity, and the **Participamos** tag when the company bid |
| **Presupuesto** | Estimated budget in the process currency |
| **Respuestas** | Responses received |
| **Estado** | Process state, color-coded |
| **Modalidad** | Procurement modality |
| **Publicación** | Publication date |
| **Cierre** | Closing date and, for open processes, the closing badge |
| an empty star | Follow / unfollow |

Sort by **Proceso**, **Presupuesto**, **Publicación** or **Cierre** by selecting
the column header. Change the page and page size at the bottom.

Use `j` and `k` to move the highlighted row and `Enter` to open it.

### Following a process

Select the star (an empty star) in the row or **Seguir** in the detail. A followed process:

- shows a filled star (a filled star) and counts in **Seguidas**;
- generates close-date alerts according to your profile preferences;
- is never removed by data retention.

Select the star again (or **Siguiendo**) to stop following.

### Saved views and density

Open the **Vistas** (*views*) menu above the table and select **Guardar vista
actual…** to save the current combination of filters under a name (up to 60
characters). Saved views appear in the same menu, where you can reapply or delete
them. The **Cómoda / Compacta** switch changes the table density. Views
and density are stored in your browser, so they are available on this device
only.

### Exporting

Select **Exportar CSV** to download the current filtered list as
`licitaciones.csv`. The file opens in Excel or LibreOffice. Cells that begin with
`=`, `+`, `-` or `@` are neutralized so that they cannot run as formulas.

## The process detail

Selecting a row opens a side panel with the process detail. The arrows in its
title move to the previous or next process of the current page.

**Header actions**

| Button | Action |
| --- | --- |
| **Seguir / Siguiendo** | Follow or unfollow; the tooltip explains the alert thresholds |
| **Análisis** | Open the AI analysis of this process (see [AI analysis](analysis.md)) |
| **Ver en SECOP** | Open the official process page in a new tab |

**Content**

- Name, state, modality, procedure state, closing badge, **Participamos** and
  phase tags.
- Description, when it adds information to the name.
- A **timeline** from publication to closing with the percentage of the period
  already elapsed.
- A table with **Entidad**, **NIT**, **Presupuesto**, **Departamento**,
  **Ciudad**, **Publicación**, **Cierre**, **Respuestas**, **Proveedores únicos**
  (*unique suppliers*), and, when SECOP provides them, **Lotes**, **Duración** and
  the award data (**Adjudicado a**, **Adjudicador**, **Justificación
  modalidad**). Without award data the table says *Pendiente de adjudicación*
  (open process) or *No informado por SECOP*.

The documents and bidders of a process are managed from its analysis page, in the
**Fuentes** (*sources*) panel; see [AI analysis](analysis.md).

## Catálogos (catalogs)

**Catálogos maestros** shows the reference data used by filters, processes and
analyses. It is read-only and maintained by the platform.

| Tab | Columns |
| --- | --- |
| **Estados** | Code, state, description |
| **Modalidades** | Code, modality, slug, description |
| **Monedas** | Code, currency, symbol, ISO code |
| **Áreas** | Code, business area |
| **Departamentos** | DANE code, department |

Counters at the top show how many entries each catalog has.
