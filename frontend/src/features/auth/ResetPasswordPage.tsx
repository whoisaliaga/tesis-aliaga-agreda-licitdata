import { useState } from 'react';
import { Alert, Button, Form, Input, Result } from 'antd';
import { usePoliticaPassword } from './usePoliticaPassword';
import { BrandLogos } from '../../shared/ui/BrandLogos';
import { Link, useSearchParams } from 'react-router-dom';

import { ApiError } from '../../shared/api/client';
import { resetPassword } from './api';

interface ResetForm {
  nuevaPassword: string;
  confirmacion: string;
}

export function ResetPasswordPage() {
  const { reglas, ayuda } = usePoliticaPassword();
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const [listo, setListo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const onSubmit = async ({ nuevaPassword }: ResetForm) => {
    setEnviando(true);
    setError(null);
    try {
      await resetPassword(token, nuevaPassword);
      setListo(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'No fue posible cambiar la contraseña');
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="auth-shell auth-shell--simple">
      <main className="auth-main">
        <div className="auth-card">
          <BrandLogos withSecop height={30} />
          {!token ? (
            <Result
              status="error"
              title="Enlace inválido"
              subTitle="El enlace no incluye un token de recuperación. Solicita uno nuevo a tu administrador."
              extra={<Link to="/login">Volver a iniciar sesión</Link>}
            />
          ) : listo ? (
            <Result
              status="success"
              title="Contraseña actualizada"
              subTitle="Por seguridad cerramos tus sesiones activas. Inicia de nuevo."
              extra={<Link to="/login">Iniciar sesión</Link>}
            />
          ) : (
            <>
              <h2 className="auth-title">Nueva contraseña</h2>
              <p className="auth-subtitle">{ayuda} No reutilices una anterior.</p>

              {error && <Alert type="error" showIcon message={error} className="auth-alert" />}

              <Form<ResetForm> layout="vertical" onFinish={onSubmit} requiredMark={false}>
                <Form.Item
                  name="nuevaPassword"
                  label="Nueva contraseña"
                  rules={reglas}
                >
                  <Input.Password autoComplete="new-password" />
                </Form.Item>

                <Form.Item
                  name="confirmacion"
                  label="Confirmar contraseña"
                  dependencies={['nuevaPassword']}
                  rules={[
                    { required: true, message: 'Confirma la contraseña' },
                    ({ getFieldValue }) => ({
                      validator(_, value) {
                        if (!value || getFieldValue('nuevaPassword') === value) {
                          return Promise.resolve();
                        }
                        return Promise.reject(new Error('Las contraseñas no coinciden'));
                      },
                    }),
                  ]}
                >
                  <Input.Password autoComplete="new-password" />
                </Form.Item>

                <Button type="primary" htmlType="submit" block loading={enviando} size="large">
                  Cambiar contraseña
                </Button>
              </Form>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
