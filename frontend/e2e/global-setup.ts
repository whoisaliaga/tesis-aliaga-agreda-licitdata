import { execFileSync } from 'node:child_process';

/**
 * Recrea los datos QA antes de cada corrida. Deja la suite repetible aunque las
 * pruebas muten perfil, seguimiento, notificaciones o la revisión del análisis.
 */
export default function globalSetup() {
  execFileSync('uv', ['run', 'python', 'scripts/qa_seed.py'], {
    cwd: '../backend',
    stdio: 'inherit',
    env: process.env,
  });
}
