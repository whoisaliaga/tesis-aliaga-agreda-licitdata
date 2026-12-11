# Notifications and profile

## Close-date alerts

LicitData warns you before the closing date of the processes you care about. The
alerts are delivered **inside the application**; there is no e-mail delivery.

How alerts are produced:

1. Once a day, the platform checks the processes in your **scope** (followed,
   participated, or both).
2. If a process closes in exactly one of the **number of days** you chose (for
   example 5, 3 or 1 days), a notification is created for you.
3. You receive at most one notification per process, threshold and closing date,
   so the same warning is never repeated. If the entity moves the closing date, the
   alerts follow the new date.

Choose the days and the scope in **Mi perfil -> Alertas de cierre** (see below).
By default you are alerted 5, 3 and 1 days before closing, for followed and
participated processes.

## The bell and Notificaciones

The bell in the header shows the number of unread notifications. Select it to
open **Notificaciones**.

| Column | Content |
| --- | --- |
| **Notificación** | Title and message |
| **Código** | The process code |
| **Fecha** | When the notification was created (Bogota time) |
| **Estado** | **Nueva** (*new*) or **Leída** (*read*) |

- Select a row to mark it as read and open the process in **Licitaciones**.
- **Marcar todas como leídas** (*mark all as read*) clears the counter.
- The list is paginated, 20 per page.

## Mi perfil (my profile)

Open it from the user menu or the command palette.

### Profile card

The card shows your photo (or initials), name, role, position, biography, e-mail,
phone and the date you joined.

- **Foto**: upload a JPEG, PNG or WebP image of up to 2 MB. The trash button
  removes it.
- **Editar perfil**: change **Nombre** (*name*, required), **Cargo**
  (*position*), **Teléfono** (*phone*) and **Biografía** (up to 500 characters),
  then **Guardar**.

Your e-mail and role are managed by an administrator.

### Alertas de cierre (closing alerts)

| Setting | Options |
| --- | --- |
| **Avisarme** (*notify me*) | Any combination of **7 días**, **5 días**, **3 días**, **1 día** before closing |
| **Alcance** (*scope*) | **Seguidas y participadas** (followed and participated), **Solo seguidas** (followed only), **Solo participadas** (participated only) |

Select **Guardar alertas** to apply.

### Seguridad (security)

**Change your password**

Enter **Contraseña actual** (*current password*) and **Nueva contraseña** (*new
password*), which must satisfy the password rules shown, and select **Cambiar
contraseña**. For security, you are signed out and must sign in again with the
new password.

**Active sessions**

**Sesiones activas** lists every device where your account is signed in:

| Column | Content |
| --- | --- |
| **Dispositivo** | Browser and system, with **Esta sesión** on the current one |
| **IP** | Network address |
| **Iniciada** | When the session started |
| **Última actividad** | Last time it was used |
| **Tiempo** | How long it has been open |
| **Vence** | When it expires |

- **Cerrar** closes one session (not available for the current one).
- **Cerrar las demás sesiones** closes all sessions except this one.

Closing a session stops it from being renewed; whoever uses it loses access as
soon as the short-lived access token they already hold expires (15 minutes by
default).

**Sign out**

**Cerrar sesión** at the bottom signs you out on this device.

## Vigilance messages (team channel)

Besides your personal alerts, the platform can send messages about promising new
opportunities to the commercial team's Telegram chat. This **vigilance** is
configured by administrators (see [Administration](administration.md)); it works
during business hours and does not depend on your profile settings. Each message
links to the process in LicitData.
