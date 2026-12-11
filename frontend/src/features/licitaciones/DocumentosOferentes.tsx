import { useState } from 'react';
import { DownloadOutlined, InfoCircleOutlined, UploadOutlined } from '@ant-design/icons';
import { App, Button, Space, Table, Tag, Tooltip, Typography, Upload } from 'antd';
import type { TableProps } from 'antd';

import { ApiError } from '../../shared/api/client';
import { descargarDocumento, type Documento } from './documentos';
import type { Oferente } from './ofertas';
import { formatDate } from './formato';
import {
  useDocumentos,
  useOferentes,
  useSincronizarDocumentos,
  useSincronizarOferentes,
  useSubirDocumento,
} from './queries';

const { Text, Title } = Typography;

const oferenteColumns: TableProps<Oferente>['columns'] = [
  { title: 'NIT', dataIndex: 'nit', width: 130 },
  {
    title: 'Proveedor',
    dataIndex: 'nombre',
    render: (valor: string | null) => valor ?? '—',
  },
  {
    title: 'Código',
    dataIndex: 'codigoProveedor',
    width: 110,
    render: (valor: string | null) => valor ?? '—',
  },
  {
    title: 'Publicación',
    dataIndex: 'fechaPublicacion',
    width: 120,
    render: (valor: string | null) => formatDate(valor),
  },
];

const documentoColumns: TableProps<Documento>['columns'] = [
  {
    title: 'Documento',
    dataIndex: 'nombre',
    render: (valor: string, registro) => (
      <div>
        <div className="cell-title">{valor}</div>
        {registro.descripcion && registro.descripcion !== valor && (
          <div className="cell-subtitle">{registro.descripcion}</div>
        )}
      </div>
    ),
  },
  {
    title: 'Tipo',
    dataIndex: 'extension',
    width: 70,
    render: (valor: string | null) => (valor ? valor.toUpperCase() : '—'),
  },
  {
    title: 'Tamaño',
    dataIndex: 'tamano',
    width: 90,
    render: (valor: number | null) =>
      valor ? `${Math.max(1, Math.round(valor / 1024))} KB` : '—',
  },
  {
    title: 'Origen',
    dataIndex: 'origen',
    width: 95,
    render: (valor: string) =>
      valor === 'manual' ? <Tag color="gold">Manual</Tag> : <Tag>Oficial</Tag>,
  },
  {
    title: 'Estado',
    dataIndex: 'estado',
    width: 110,
    render: (valor: string) => {
      const color =
        valor === 'listo'
          ? 'green'
          : valor === 'error'
            ? 'red'
            : valor === 'descargando'
              ? 'blue'
              : 'default';
      return <Tag color={color}>{valor}</Tag>;
    },
  },
];


export function OferentesPanel({
  codigo,
  puedeSincronizar = true,
}: {
  codigo: string | null;
  puedeSincronizar?: boolean;
}) {
  const oferentes = useOferentes(codigo);
  const sincronizarOferentes = useSincronizarOferentes(codigo);
  const { message } = App.useApp();
  const listaOferentes = oferentes.data?.items ?? [];

  const onTraerOferentes = async () => {
    try {
      const resultado = await sincronizarOferentes.mutateAsync();
      message.success(`${resultado.sincronizados} oferentes actualizados`);
    } catch (caught) {
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible traer oferentes',
      );
    }
  };

  return (
    <>
    <div className="detail-docs-header">
      <Title level={5} className="detail-section">
        Oferentes{' '}
        <Tooltip title="Consulta en el dataset oficial de proponentes de SECOP (hgi6-6wh3) quiénes se presentaron al proceso. No incluye montos; solo identidad y fecha.">
          <InfoCircleOutlined style={{ fontSize: 13, color: 'var(--brand-muted)' }} />
        </Tooltip>
      </Title>
      <Space>
        <Text type="secondary">
          {oferentes.isLoading ? 'Cargando…' : `${listaOferentes.length} oferentes`}
        </Text>
        {puedeSincronizar && (
          <Tooltip title="Se consulta bajo demanda porque los proponentes viven en un dataset distinto al del proceso. Es idempotente: puedes repetirlo sin duplicar.">
            <Button
              size="small"
              onClick={onTraerOferentes}
              loading={sincronizarOferentes.isPending}
            >
              Traer oferentes
            </Button>
          </Tooltip>
        )}
      </Space>
    </div>
    {listaOferentes.length > 0 && (
    <Table<Oferente>
      rowKey="id"
      size="small"
      columns={oferenteColumns}
      dataSource={listaOferentes}
      pagination={false}
      locale={{
        emptyText: oferentes.isError
          ? 'No fue posible cargar oferentes'
          : 'Sin oferentes cargados. Usa “Traer oferentes”.',
      }}
    />
    )}
    
    </>
  );
}

export function DocumentosPanel({
  codigo,
  puedeSincronizar = true,
}: {
  codigo: string | null;
  puedeSincronizar?: boolean;
}) {
  const documentos = useDocumentos(codigo);
  const sincronizar = useSincronizarDocumentos(codigo);
  const subir = useSubirDocumento(codigo);
  const { message } = App.useApp();
  const [descargando, setDescargando] = useState<number | null>(null);
  const listaDocumentos = documentos.data?.items ?? [];

  const onSincronizar = async () => {
    try {
      const resultado = await sincronizar.mutateAsync();
      message.success(
        `${resultado.indexados} documentos indexados. La descarga continúa en segundo plano.`,
      );
    } catch (caught) {
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible traer documentos',
      );
    }
  };

  const onDescargar = async (documento: Documento) => {
    if (!codigo) return;
    setDescargando(documento.id);
    try {
      const blob = await descargarDocumento(codigo, documento.id);
      const url = URL.createObjectURL(blob);
      const enlace = document.createElement('a');
      enlace.href = url;
      enlace.download = documento.nombre;
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(url);
    } catch (caught) {
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible descargar',
      );
    } finally {
      setDescargando(null);
    }
  };

  return (
    <>
    <div className="detail-docs-header">
      <Title level={5} className="detail-section">
        Documentos{' '}
        <Tooltip title="Índice oficial de SECOP Archivos. Se descargan los PDFs a MinIO y se guarda su estado; no se descargan todos los procesos de golpe.">
          <InfoCircleOutlined style={{ fontSize: 13, color: 'var(--brand-muted)' }} />
        </Tooltip>
      </Title>
      <Space>
        <Text type="secondary">
          {documentos.isLoading ? 'Cargando…' : `${listaDocumentos.length} documentos`}
        </Text>
        {puedeSincronizar && (
          <Tooltip title="Indexa los documentos del proceso y programa su descarga en segundo plano. La lista se actualiza sola cuando están listos.">
            <Button
              size="small"
              onClick={onSincronizar}
              loading={sincronizar.isPending}
            >
              Traer documentos
            </Button>
          </Tooltip>
        )}
        <Tooltip title="Sube un archivo descargado manualmente de SECOP cuando el archivo oficial todavía no lo publica.">
          <Upload
            multiple
            accept=".pdf,.doc,.docx,.xls,.xlsx,.zip"
            showUploadList={false}
            beforeUpload={(archivo) => {
              subir.mutate(archivo, {
                onSuccess: () =>
                  message.success('Documento cargado; se extraerá el texto'),
                onError: (caught) =>
                  message.error(
                    caught instanceof ApiError
                      ? caught.message
                      : 'No fue posible cargar el documento',
                  ),
              });
              return false;
            }}
          >
            <Button size="small" icon={<UploadOutlined />} loading={subir.isPending}>
              Subir archivo
            </Button>
          </Upload>
        </Tooltip>
      </Space>
    </div>
    {listaDocumentos.length > 0 && (
    <Table<Documento>
      rowKey="id"
      size="small"
      columns={[
        ...(documentoColumns ?? []),
        {
          title: '',
          key: 'acciones',
          width: 130,
          render: (_, registro) =>
            registro.estado === 'listo' ? (
              <Button
                size="small"
                icon={<DownloadOutlined />}
                loading={descargando === registro.id}
                onClick={() => onDescargar(registro)}
              >
                Descargar
              </Button>
            ) : null,
        },
      ]}
      dataSource={listaDocumentos}
      pagination={false}
      locale={{
        emptyText: documentos.isError
          ? 'No fue posible cargar documentos'
          : 'Sin documentos indexados. Usa “Traer documentos”.',
      }}
    />
    )}
    </>
  );
}
