import { lazy, Suspense, useState } from 'react';
import { Alert, Button, Form, Input, Modal } from 'antd';
import { BellOutlined, FileSearchOutlined, MoonOutlined, RobotOutlined, SunOutlined } from '@ant-design/icons';
import { LockOutlined, MailOutlined } from '@ant-design/icons';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';

import { brand } from '../../shared/brand';
import { BrandLogos } from '../../shared/ui/BrandLogos';
import { ApiError } from '../../shared/api/client';
import { useTheme } from '../../shared/theme/themeContext';
import { useAuth } from './useAuth';

interface LoginForm {
  email: string;
  password: string;
}

// Decorative and ~18 KB of logo paths: loaded after the form, outside the
// initial payload budget.
const TechStack = lazy(() => import('./TechStack').then((m) => ({ default: m.TechStack })));

export function LoginPage() {
  const { usuario, cargando, iniciarSesion, iniciarMfa } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [desafio, setDesafio] = useState<string | null>(null);
  const [recuperacion, setRecuperacion] = useState(false);
  const [info, setInfo] = useState<'como' | 'ayuda' | 'acerca' | null>(null);
  const navigate = useNavigate();
  const { mode, toggle } = useTheme();
  const location = useLocation();
  const destino = (location.state as { desde?: string } | null)?.desde ?? '/';

  if (!cargando && usuario) return <Navigate to={destino} replace />;

  const onSubmit = async (values: LoginForm) => {
    setEnviando(true);
    setError(null);
    try {
      const reto = await iniciarSesion(values.email, values.password);
      if (reto) {
        setDesafio(reto.challenge);
        return;
      }
      navigate(destino, { replace: true });
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : 'No fue posible iniciar sesión',
      );
    } finally {
      setEnviando(false);
    }
  };

  const onMfa = async (values: { codigo: string }) => {
    if (!desafio) return;
    setEnviando(true);
    setError(null);
    try {
      await iniciarMfa(desafio, values.codigo);
      navigate(destino, { replace: true });
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : 'Código de verificación inválido',
      );
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="auth-shell">
      <aside className="auth-panel">
        <div className="auth-panel__content">
          <span className="auth-panel__accent" aria-hidden />
          <h1 className="auth-panel__claim">
            Decisiones de contratación pública con evidencia, no con intuición.
          </h1>
          <p className="auth-panel__text">
            Procesos de SECOP II, competidores y análisis documental en un solo lugar.
          </p>
          <ul className="auth-panel__chips">
            <li>Procesos SECOP II</li>
            <li>Análisis con IA</li>
            <li>Alertas de cierre</li>
          </ul>
          <Suspense fallback={null}>
            <TechStack />
          </Suspense>
        </div>
      </aside>

      <main className="auth-main">
        <nav className="auth-nav" aria-label="Información">
          <Button type="text" onClick={() => setInfo('como')}>
            Cómo funciona
          </Button>
          <Button type="text" onClick={() => setInfo('ayuda')}>
            Ayuda
          </Button>
          <Button type="text" onClick={() => setInfo('acerca')}>
            Acerca de
          </Button>
          <Button
            type="text"
            aria-label="Cambiar tema"
            icon={mode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
            onClick={toggle}
          />
        </nav>
        <div className="auth-card">
          <div className="reveal" style={{ '--i': 0 } as React.CSSProperties}>
            <BrandLogos withSecop height={34} />
          </div>
          <h2 className="auth-title reveal" style={{ '--i': 1 } as React.CSSProperties}>
            Iniciar sesión
          </h2>
          <p className="auth-subtitle reveal" style={{ '--i': 2 } as React.CSSProperties}>
            Usa las credenciales asignadas por tu administrador.
          </p>

          {error && (
            <Alert
              key={error}
              type="error"
              showIcon
              message={error}
              className="auth-alert auth-alert--shake"
              role="alert"
            />
          )}

          {desafio && (
            <Form<{ codigo: string }>
              layout="vertical"
              onFinish={onMfa}
              requiredMark={false}
              className="auth-form reveal"
              style={{ '--i': 3 } as React.CSSProperties}
            >
              <p className="auth-subtitle">
                Tu cuenta tiene segundo factor. Ingresa el código de 6 dígitos de tu
                aplicación autenticadora.
              </p>
              <Form.Item
                name="codigo"
                label="Código de verificación"
                rules={[
                  { required: true, message: 'Ingresa el código' },
                  { len: 6, message: 'Son 6 dígitos' },
                ]}
              >
                <Input
                  size="large"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder="123456"
                  maxLength={6}
                />
              </Form.Item>
              <Button type="primary" htmlType="submit" block loading={enviando} size="large">
                Verificar
              </Button>
            </Form>
          )}

          <Form<LoginForm>
            layout="vertical"
            onFinish={onSubmit}
            requiredMark={false}
            className="auth-form reveal"
            style={{
              '--i': 3,
              display: desafio ? 'none' : undefined,
            } as React.CSSProperties}
          >
            <Form.Item
              name="email"
              label="Email"
              rules={[
                { required: true, message: 'Ingresa tu email' },
                { type: 'email', message: 'Email inválido' },
              ]}
            >
              <Input size="large" prefix={<MailOutlined />} placeholder="nombre@empresa.com" autoComplete="email" />
            </Form.Item>

            <Form.Item
              name="password"
              label="Contraseña"
              rules={[{ required: true, message: 'Ingresa tu contraseña' }]}
            >
              <Input.Password
                size="large"
                prefix={<LockOutlined />}
                placeholder="Contraseña"
                autoComplete="current-password"
              />
            </Form.Item>

            <Button type="primary" htmlType="submit" block loading={enviando} size="large">
              Entrar
            </Button>
          </Form>

          <div className="auth-links reveal" style={{ '--i': 4 } as React.CSSProperties}>
            <Button type="link" onClick={() => setRecuperacion(true)}>
              Olvidé mi contraseña
            </Button>
          </div>
          <p className="auth-foot reveal" style={{ '--i': 5 } as React.CSSProperties}>
            SECOP II · Colombia
          </p>

          <Modal
            open={info === 'como'}
            title="Cómo funciona"
            onCancel={() => setInfo(null)}
            footer={<Button type="primary" onClick={() => setInfo(null)}>Entendido</Button>}
          >
            <ul className="info-list">
              <li>
                <FileSearchOutlined />
                <span>
                  <strong>Busca</strong> procesos de SECOP II con filtros por estado, modalidad,
                  entidad y fechas.
                </span>
              </li>
              <li>
                <RobotOutlined />
                <span>
                  <strong>Analiza</strong> los documentos con IA y revisa la recomendación con tu
                  equipo.
                </span>
              </li>
              <li>
                <BellOutlined />
                <span>
                  <strong>Sigue</strong> los procesos que te interesan y recibe alertas antes del
                  cierre.
                </span>
              </li>
            </ul>
          </Modal>

          <Modal
            open={info === 'ayuda'}
            title="Ayuda"
            onCancel={() => setInfo(null)}
            footer={<Button type="primary" onClick={() => setInfo(null)}>Entendido</Button>}
          >
            <p>Las credenciales las asigna el administrador de la plataforma.</p>
            <p>
              Si no puedes ingresar, verifica tu email y contraseña. Si olvidaste tu contraseña,
              usa “Olvidé mi contraseña”.
            </p>
          </Modal>

          <Modal
            open={info === 'acerca'}
            title={`Acerca de ${brand.productName}`}
            onCancel={() => setInfo(null)}
            footer={<Button type="primary" onClick={() => setInfo(null)}>Cerrar</Button>}
          >
            <p>{brand.productName}: {brand.productSubtitle.toLowerCase()} (SECOP II).</p>
            <p>
              Proyecto para la Agencia Nacional de Contratación Pública
              – Colombia Compra Eficiente.
            </p>
          </Modal>

          <Modal
            open={recuperacion}
            title="Recuperar acceso"
            onCancel={() => setRecuperacion(false)}
            footer={
              <Button type="primary" onClick={() => setRecuperacion(false)}>
                Entendido
              </Button>
            }
          >
            <p>
              La recuperación de contraseña la gestiona un administrador. Solicita un
              enlace de recuperación a tu administrador de plataforma.
            </p>
            <p>
              El enlace es de un solo uso y expira en 30 minutos. Por seguridad, no se
              envían contraseñas por correo.
            </p>
          </Modal>
        </div>
      </main>
    </div>
  );
}
