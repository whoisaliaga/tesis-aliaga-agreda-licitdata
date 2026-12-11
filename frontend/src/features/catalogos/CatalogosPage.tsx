import { Alert, Card, Col, Row, Skeleton, Statistic, Table, Tabs, Tag } from 'antd';
import type { TableProps } from 'antd';

import { useCatalogos } from './queries';
import type {
  AreaNegocio,
  Departamento,
  EstadoLicitacion,
  Moneda,
  TipoLicitacion,
} from './api';
import { PageHeader } from '../../shared/ui/PageHeader';



const estadosColumns: TableProps<EstadoLicitacion>['columns'] = [
  { title: 'Código', dataIndex: 'codigo', width: 90, className: 'mono', sorter: (a, b) => a.codigo - b.codigo },
  { title: 'Estado', dataIndex: 'nombre' },
  { title: 'Descripción', dataIndex: 'descripcion', render: (value: string | null) => value ?? '—' },
];

const tiposColumns: TableProps<TipoLicitacion>['columns'] = [
  { title: 'Código', dataIndex: 'codigo', width: 110, className: 'mono' },
  { title: 'Modalidad', dataIndex: 'nombre' },
  {
    title: 'Slug',
    dataIndex: 'slug',
    width: 130,
    render: (value: string) => <Tag>{value}</Tag>,
  },
  { title: 'Descripción', dataIndex: 'descripcion', render: (value: string | null) => value ?? '—' },
];

const monedasColumns: TableProps<Moneda>['columns'] = [
  { title: 'Código', dataIndex: 'codigo', width: 90, className: 'mono' },
  { title: 'Moneda', dataIndex: 'nombre' },
  { title: 'Símbolo', dataIndex: 'simbolo', width: 100 },
  { title: 'ISO', dataIndex: 'codigoIso', width: 100, render: (value: string) => <Tag>{value}</Tag> },
];

const areasColumns: TableProps<AreaNegocio>['columns'] = [
  { title: 'Código', dataIndex: 'codigo', width: 90, className: 'mono' },
  { title: 'Área de negocio', dataIndex: 'nombre' },
];

const departamentosColumns: TableProps<Departamento>['columns'] = [
  { title: 'Código DANE', dataIndex: 'codigo', width: 120, className: 'mono' },
  { title: 'Departamento', dataIndex: 'nombre' },
];

export function CatalogosPage() {
  const { data, isLoading, isError, error } = useCatalogos();

  const conteos = [
    { label: 'Estados', value: data?.estadosLicitacion.length ?? 0 },
    { label: 'Modalidades', value: data?.tiposLicitacion.length ?? 0 },
    { label: 'Monedas', value: data?.monedas.length ?? 0 },
    { label: 'Áreas de negocio', value: data?.areasNegocio.length ?? 0 },
    { label: 'Departamentos', value: data?.departamentos.length ?? 0 },
  ];

  return (
    <div className="page">
      <PageHeader
        title="Catálogos maestros"
        description="Datos de referencia que gobiernan licitaciones, propuestas y análisis. Una sola fuente, versionada en migraciones."
      />

      {isError && (
        <Alert
          type="error"
          showIcon
          className="page-alert"
          message="No fue posible cargar los catálogos"
          description={(error as Error)?.message}
        />
      )}

      {isLoading ? (
        <Card>
          <Skeleton active paragraph={{ rows: 8 }} />
        </Card>
      ) : (
        <>
          <Row gutter={[16, 16]} className="stat-row">
            {conteos.map((item) => (
              <Col key={item.label} xs={12} sm={8} md={8} lg={4} flex="1 1 160px">
                <Card className="stat-card">
                  <Statistic title={item.label} value={item.value} />
                </Card>
              </Col>
            ))}
          </Row>

          <Card className="tabs-card">
            <Tabs
              defaultActiveKey="estados"
              items={[
                {
                  key: 'estados',
                  label: `Estados (${data?.estadosLicitacion.length ?? 0})`,
                  children: (
                    <Table
                      rowKey="codigo"
                      size="middle"
                      columns={estadosColumns}
                      dataSource={data?.estadosLicitacion}
                      pagination={false}
                    />
                  ),
                },
                {
                  key: 'tipos',
                  label: `Modalidades (${data?.tiposLicitacion.length ?? 0})`,
                  children: (
                    <Table
                      rowKey="codigo"
                      size="middle"
                      columns={tiposColumns}
                      dataSource={data?.tiposLicitacion}
                      pagination={false}
                    />
                  ),
                },
                {
                  key: 'monedas',
                  label: `Monedas (${data?.monedas.length ?? 0})`,
                  children: (
                    <Table
                      rowKey="codigo"
                      size="middle"
                      columns={monedasColumns}
                      dataSource={data?.monedas}
                      pagination={false}
                    />
                  ),
                },
                {
                  key: 'areas',
                  label: `Áreas (${data?.areasNegocio.length ?? 0})`,
                  children: (
                    <Table
                      rowKey="codigo"
                      size="middle"
                      columns={areasColumns}
                      dataSource={data?.areasNegocio}
                      pagination={false}
                    />
                  ),
                },
                {
                  key: 'departamentos',
                  label: `Departamentos (${data?.departamentos.length ?? 0})`,
                  children: (
                    <Table
                      rowKey="codigo"
                      size="middle"
                      columns={departamentosColumns}
                      dataSource={data?.departamentos}
                      pagination={{ pageSize: 12, showSizeChanger: false }}
                    />
                  ),
                },
              ]}
            />
          </Card>
        </>
      )}
    </div>
  );
}
