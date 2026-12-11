import { useEffect, useMemo, useState } from 'react';
import { App, Alert, Button, Card, Input, Popconfirm, Select, Space, Tag, Typography } from 'antd';
import {
  CheckCircleFilled,
  CloudServerOutlined,
  ExclamationCircleFilled,
  LockOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons';

import { ApiError } from '../../shared/api/client';
import { useAuth } from '../auth/useAuth';
import { SeguridadClavesModal } from './SeguridadClavesModal';
import type { ConfiguracionIA, ProveedorIA } from './configuracionIa';
import {
  borrarClaveIA,
  guardarClaveIA,
  guardarConfiguracionIA,
  obtenerConfiguracionIA,
  probarConfiguracionIA,
} from './configuracionIa';

const { Paragraph, Title, Text } = Typography;

const DESCRIPCION: Record<string, string> = {
  minimax: 'Suscripción M Plan. Costo fijo mensual.',
  llmapi: 'Pago por uso. Modelos DeepSeek y Gemma.',
  openrouter: 'Pago por uso. Acceso a varios fabricantes con una sola key.',
  subq: 'Pago por uso. Modelo Savant, con razonamiento.',
};

export function ConfiguracionIaPage() {
  const [configuracion, setConfiguracion] = useState<ConfiguracionIA | null>(null);
  const [proveedor, setProveedor] = useState<string>('');
  const [modelo, setModelo] = useState<string>('');
  const [guardando, setGuardando] = useState(false);
  const [probando, setProbando] = useState(false);
  const [prueba, setPrueba] = useState<{ ok: boolean; mensaje: string } | null>(null);
  const [nuevaClave, setNuevaClave] = useState('');
  const [validando, setValidando] = useState(false);
  const [errorClave, setErrorClave] = useState<string | null>(null);
  const [verSeguridad, setVerSeguridad] = useState(false);
  const { message } = App.useApp();
  const { usuario } = useAuth();
  const esSuperadmin = usuario?.rol === 'superadmin';

  const aplicar = (data: ConfiguracionIA) => {
    setConfiguracion(data);
    setProveedor(data.proveedor);
    setModelo(data.modelo);
  };

  useEffect(() => {
    obtenerConfiguracionIA()
      .then(aplicar)
      .catch((error) => {
        message.error(
          error instanceof ApiError ? error.message : 'No fue posible cargar la configuración',
        );
      });
  }, [message]);

  const proveedores: ProveedorIA[] = useMemo(
    () => configuracion?.proveedores ?? [],
    [configuracion],
  );
  const elegido = proveedores.find((p) => p.clave === proveedor);
  const cambios =
    !!configuracion && (proveedor !== configuracion.proveedor || modelo !== configuracion.modelo);

  const elegirProveedor = (p: ProveedorIA) => {
    setProveedor(p.clave);
    setModelo(p.clave === configuracion?.proveedor ? configuracion.modelo : p.modelos[0]);
    setPrueba(null);
    setNuevaClave('');
    setErrorClave(null);
  };

  const onValidarClave = async () => {
    if (!elegido) return;
    setValidando(true);
    setErrorClave(null);
    try {
      const data = await guardarClaveIA(elegido.clave, nuevaClave.trim());
      setConfiguracion(data);
      setNuevaClave('');
      message.success(`API key de ${elegido.nombre} validada y guardada`);
    } catch (error) {
      setErrorClave(error instanceof ApiError ? error.message : 'No fue posible validar la key');
    } finally {
      setValidando(false);
    }
  };

  const onQuitarClave = async () => {
    if (!elegido) return;
    try {
      setConfiguracion(await borrarClaveIA(elegido.clave));
      message.success(`API key de ${elegido.nombre} eliminada`);
    } catch (error) {
      message.error(error instanceof ApiError ? error.message : 'No fue posible quitar la key');
    }
  };

  const onGuardar = async () => {
    setGuardando(true);
    try {
      aplicar(await guardarConfiguracionIA({ proveedor, modelo }));
      setPrueba(null);
      message.success('Configuración de IA guardada');
    } catch (error) {
      message.error(error instanceof ApiError ? error.message : 'No fue posible guardar');
    } finally {
      setGuardando(false);
    }
  };

  const onProbar = async () => {
    setProbando(true);
    setPrueba(null);
    try {
      setPrueba(await probarConfiguracionIA());
    } catch (error) {
      setPrueba({
        ok: false,
        mensaje: error instanceof ApiError ? error.message : 'No fue posible probar',
      });
    } finally {
      setProbando(false);
    }
  };

  return (
    <div className="page config-ia">
      <div className="page-hero">
        <div>
          <Title level={2} className="page-hero__title">
            Configuración de IA
          </Title>
          <Paragraph className="page-hero__subtitle">
            Elige qué proveedor usa la plataforma y con qué modelo. Por seguridad, las API keys
            se pueden cargar acá (solo superadmin, validadas antes de guardarse) o fijarse en el
            archivo .env del servidor, que siempre tiene prioridad.
          </Paragraph>
        </div>
        <Button icon={<SafetyCertificateOutlined />} onClick={() => setVerSeguridad(true)}>
          Cómo protegemos las keys
        </Button>
      </div>

      <Card className="panel" loading={!configuracion}>
        <Title level={4} className="config-ia__subtitulo">
          Proveedor
        </Title>
        <div className="config-ia__proveedores" role="radiogroup" aria-label="Proveedor de IA">
          {proveedores.map((p) => {
            const activo = configuracion?.proveedor === p.clave;
            const seleccionado = proveedor === p.clave;
            return (
              <button
                key={p.clave}
                type="button"
                role="radio"
                aria-checked={seleccionado}
                className={`config-ia__proveedor${seleccionado ? ' is-selected' : ''}`}
                onClick={() => elegirProveedor(p)}
              >
                <span className="config-ia__proveedor-cabecera">
                  <strong>{p.nombre}</strong>
                  {activo && <Tag color="red">En uso</Tag>}
                </span>
                <Text type="secondary" className="config-ia__proveedor-texto">
                  {DESCRIPCION[p.clave]}
                </Text>
                <span
                  className={`config-ia__estado${p.apiKeyConfigurada ? ' is-ok' : ' is-falta'}`}
                >
                  {p.apiKeyConfigurada ? <CheckCircleFilled /> : <ExclamationCircleFilled />}
                  {!p.apiKeyConfigurada
                    ? 'Sin key'
                    : p.origen === 'env'
                      ? `Key del servidor ${p.apiKeyMask ?? ''}`
                      : `Key cargada ${p.apiKeyMask ?? ''}`}
                </span>
              </button>
            );
          })}
        </div>

        {elegido && (
          <>
            <section className="config-ia__clave" aria-label={`API key de ${elegido.nombre}`}>
              <div className="config-ia__clave-titulo">
                <Text strong>API key</Text>
                <Button type="link" size="small" onClick={() => setVerSeguridad(true)}>
                  ¿Es seguro?
                </Button>
              </div>
              {elegido.origen === 'env' ? (
                <div className="config-ia__clave-estado">
                  <CloudServerOutlined />
                  <span>
                    Gestionada por el servidor ({elegido.apiKeyMask}). Se cambia en{' '}
                    <Text code>{elegido.variableEntorno}</Text> del archivo .env.
                  </span>
                </div>
              ) : (
                <>
                  {elegido.origen === 'interfaz' && (
                    <div className="config-ia__clave-estado">
                      <CheckCircleFilled className="config-ia__ok" />
                      <span>Cargada desde la interfaz ({elegido.apiKeyMask}).</span>
                      {esSuperadmin && (
                        <Popconfirm
                          title={`¿Quitar la API key de ${elegido.nombre}?`}
                          description="El análisis con este proveedor quedará en pausa."
                          okText="Quitar"
                          cancelText="Cancelar"
                          onConfirm={onQuitarClave}
                        >
                          <Button type="link" danger size="small">
                            Quitar
                          </Button>
                        </Popconfirm>
                      )}
                    </div>
                  )}
                  {esSuperadmin ? (
                    <>
                      <Space.Compact className="config-ia__clave-form">
                        <Input.Password
                          prefix={<LockOutlined />}
                          autoComplete="new-password"
                          placeholder={
                            elegido.apiKeyConfigurada
                              ? 'Pega una nueva key para reemplazarla'
                              : `Pega la API key de ${elegido.nombre}`
                          }
                          value={nuevaClave}
                          onChange={(e) => {
                            setNuevaClave(e.target.value);
                            setErrorClave(null);
                          }}
                          onPressEnter={onValidarClave}
                          aria-label={`Nueva API key de ${elegido.nombre}`}
                        />
                        <Button
                          type="primary"
                          onClick={onValidarClave}
                          loading={validando}
                          disabled={nuevaClave.trim().length < 8}
                        >
                          Validar y guardar
                        </Button>
                      </Space.Compact>
                      <Text type="secondary" className="config-ia__ayuda">
                        La key se prueba contra {elegido.nombre} antes de guardarse; si no
                        responde bien, no se guarda. Queda cifrada y no se vuelve a mostrar. Si se
                        carga <Text code>{elegido.variableEntorno}</Text> en el .env, esa manda.
                      </Text>
                      {errorClave && (
                        <Alert type="error" showIcon message={errorClave} className="config-ia__alerta" />
                      )}
                    </>
                  ) : (
                    !elegido.apiKeyConfigurada && (
                      <Alert
                        type="warning"
                        showIcon
                        className="config-ia__alerta"
                        message={`Falta la API key de ${elegido.nombre}`}
                        description="Pídele a un superadmin que la cargue, o que se configure en el .env del servidor."
                      />
                    )
                  )}
                </>
              )}
            </section>

            <div className="config-ia__fila">
              <div className="config-ia__campo">
                <Text strong>Modelo</Text>
                <Select
                  value={modelo}
                  onChange={setModelo}
                  options={elegido.modelos.map((m) => ({ value: m, label: m }))}
                  aria-label="Modelo"
                />
              </div>
              <div className="config-ia__campo">
                <Text strong>Endpoint</Text>
                <Text code className="config-ia__endpoint">
                  {elegido.baseUrl}
                </Text>
              </div>
            </div>

            <Space wrap>
              <Button type="primary" onClick={onGuardar} loading={guardando} disabled={!cambios}>
                Guardar
              </Button>
              <Button onClick={onProbar} loading={probando} disabled={cambios}>
                Probar conexión
              </Button>
              {cambios && <Text type="secondary">Guarda para poder probar el proveedor elegido.</Text>}
              {!cambios && configuracion?.actualizadoEn && (
                <Text type="secondary">
                  Actualizado: {new Date(configuracion.actualizadoEn).toLocaleString('es-CO')}
                </Text>
              )}
            </Space>

            {prueba && (
              <Alert
                className="config-ia__alerta"
                type={prueba.ok ? 'success' : 'error'}
                showIcon
                message={prueba.mensaje}
              />
            )}
          </>
        )}
      </Card>
      <SeguridadClavesModal abierto={verSeguridad} onCerrar={() => setVerSeguridad(false)} />
    </div>
  );
}
