# 11. User guide

This guide explains how to use LicitData through its web interface. It is written
for analysts, bid managers and administrators. The interface is in Spanish
because its users work in Colombia; this guide writes every on-screen label in
**bold Spanish** as it appears, followed by its English meaning the first time it
is used.

Every authenticated user has at least the `analista` role, so every page except
the administration group is available to everyone. The administration pages are
visible only to the `admin` and `superadmin` roles (see
[requirements](../02-requirements/index.md) for the full permission matrix).

## Contents

| Page | For | What it covers |
| --- | --- | --- |
| [Getting started](getting-started.md) | Everyone | Signing in, the second factor, recovering access, the layout, the command palette, themes and keyboard shortcuts |
| [Home, opportunities and catalogs](home-and-opportunities.md) | Analysts | The **Inicio** dashboard, searching and filtering in **Licitaciones**, saved views, following, exporting, the process detail, and **Catálogos** |
| [AI analysis](analysis.md) | Analysts, bid managers | Starting an analysis, following its progress, reading the report, checking the evidence, uploading missing documents, human review and questions for the entity |
| [Notifications and profile](notifications-and-profile.md) | Everyone | Close-date alerts, **Notificaciones**, **Mi perfil**, password and sessions |
| [Administration](administration.md) | Administrators | Users, access audit, activity log, synchronization, AI configuration and vigilance criteria |
| [Frequently asked questions](faq.md) | Everyone | Common situations and how to resolve them |

## A typical working day

```mermaid
flowchart LR
    login[Sign in] --> home[Inicio:<br/>what needs attention]
    home --> list[Licitaciones:<br/>search and filter]
    list --> detail[Process detail]
    detail --> follow[Follow the process]
    detail --> analysis[Análisis:<br/>AI report]
    analysis --> evidence[Check evidence<br/>and sources]
    evidence --> review[Human review<br/>and decision]
    review --> questions[Questions for<br/>the entity]
    follow --> alerts[Close-date alerts]
```

1. Open **Inicio** to see the processes that close soon and the ones you follow.
2. Search in **Licitaciones** for new opportunities and follow the relevant ones.
3. Open **Análisis** for a promising process; the AI report is generated once and
   shared with your team.
4. Check the evidence, record your review and decision, and coordinate the
   questions for the entity.
5. Watch the bell for close-date alerts.

## Conventions used in the interface

| Element | Meaning |
| --- | --- |
| Star (an empty star / a filled star) | Follow / following a process |
| **Participamos** tag | The company has submitted an offer to the process |
| Closing badge (*Cierra hoy*, *Cierra mañana*, *Cierra en N días*, *Cerrada*) | Days left until the closing date in Bogota time; red at 3 days or less, orange at 7 days or less |
| **Desactualizado** tag | The inputs of an analysis changed after it was produced |
| ⓘ icons and tooltips | Explanations of filters, counters and sources |
| **Cómo funciona** buttons | Explanations of how an administration page works |

All dates and times are shown in the `America/Bogota` time zone and amounts in
Colombian format (for example, `$ 1.250.000.000`).
