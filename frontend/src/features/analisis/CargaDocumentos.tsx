import { useEffect, useState } from 'react';
import { InboxOutlined, ReloadOutlined } from '@ant-design/icons';
import { App, Button, Checkbox, Space, Typography, Upload } from 'antd';

import { ApiError } from '../../shared/api/client';
import { useSubirDocumento } from '../licitaciones/queries';
import { useRegenerarAnalisis } from './queries';

const { Text } = Typography;

/** Carga manual de varios archivos del proceso y reanálisis con un clic. */
export function CargaDocumentos({ codigo }: { codigo: string }) {
  const { message } = App.useApp();
  const subir = useSubirDocumento(codigo);
  const regenerar = useRegenerarAnalisis(codigo);
  const [subidos, setSubidos] = useState(0);
  const [pendientes, setPendientes] = useState(0);
  const [automatico, setAutomatico] = useState(false);

  const reanalizar = () => {
    setSubidos(0);
    regenerar.mutate(undefined, {
      onSuccess: () => message.success('Reanálisis en curso con los documentos nuevos'),
      onError: (caught) =>
        message.error(caught instanceof ApiError ? caught.message : 'No fue posible reanalizar'),
    });
  };

  // Con reanálisis automático, espera a que termine el lote antes de relanzar.
  useEffect(() => {
    if (!automatico || subidos === 0 || pendientes > 0) return;
    const temporizador = setTimeout(reanalizar, 1200);
    return () => clearTimeout(temporizador);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [automatico, subidos, pendientes]);

  return (
    <Space direction="vertical" size={8} style={{ width: '100%' }}>
      <Upload.Dragger
        multiple
        accept=".pdf,.doc,.docx,.xls,.xlsx,.zip"
        showUploadList={false}
        disabled={subir.isPending}
        beforeUpload={(archivo) => {
          setPendientes((n) => n + 1);
          subir.mutate(archivo, {
            onSuccess: () => setSubidos((n) => n + 1),
            onError: (caught) =>
              message.error(
                `${archivo.name}: ${
                  caught instanceof ApiError ? caught.message : 'no se pudo cargar'
                }`,
              ),
            onSettled: () => setPendientes((n) => n - 1),
          });
          return false;
        }}
      >
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">Arrastra aquí los documentos del proceso</p>
        <p className="ant-upload-hint">
          Descárgalos desde SECOP (PDF, Word, Excel o ZIP) y súbelos todos juntos.
        </p>
      </Upload.Dragger>
      {(subidos > 0 || pendientes > 0) && (
        <Space size={12} wrap>
          <Text>
            {pendientes > 0
              ? `Subiendo… (${pendientes} en cola)`
              : `${subidos} documento${subidos === 1 ? '' : 's'} nuevo${subidos === 1 ? '' : 's'}`}
          </Text>
          <Button
            type="primary"
            icon={<ReloadOutlined />}
            disabled={pendientes > 0 || subidos === 0}
            loading={regenerar.isPending}
            onClick={reanalizar}
          >
            Reanalizar ahora
          </Button>
        </Space>
      )}
      <Checkbox checked={automatico} onChange={(e) => setAutomatico(e.target.checked)}>
        Reanalizar automáticamente al terminar de subir
      </Checkbox>
    </Space>
  );
}
