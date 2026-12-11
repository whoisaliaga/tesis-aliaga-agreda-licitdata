import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  DownloadOutlined,
  BookOutlined,
  CloseOutlined,
  FilterOutlined,
  InboxOutlined,
  ReloadOutlined,
  SearchOutlined,
  StarFilled,
  StarOutlined,
} from '@ant-design/icons';
import {
  App,
  Badge,
  Button,
  Card,
  Checkbox,
  Col,
  DatePicker,
  Dropdown,
  Input,
  Modal,
  Skeleton,
  InputNumber,
  Row,
  Segmented,
  Select,
  Space,
  Switch,
  Tooltip,
  Table,
  Tag,
  Typography,
} from 'antd';
import type { InputRef, TableProps } from 'antd';
import { useSearchParams } from 'react-router-dom';

import { useCatalogos } from '../catalogos/queries';
import { ApiError } from '../../shared/api/client';
import {
  construirParams,
  exportarCsv,
  filtrosDesdeParams,
  filtrosIniciales,
  type FiltrosLicitaciones,
  type LicitacionResumen,
  type SortBy,
} from './api';
import {
  diasParaCierre,
  estadoColor,
  etiquetaCierre,
  tonoCierre,
  formatDate,
  formatMoney,
  formatNumber,
} from './formato';
import { LicitacionDetalleDrawer } from './LicitacionDetalleDrawer';
import { Resaltado } from './Resaltado';
import { useLicitaciones, useSeguimiento, useUltimaSincronizacion } from './queries';
import { KpiStrip, type VistaKpi } from './KpiStrip';
import { EmptyState } from '../../shared/ui/EmptyState';
import { StatusPill } from '../../shared/ui/StatusPill';
import { PageHeader } from '../../shared/ui/PageHeader';

const { Text } = Typography;
const { RangePicker } = DatePicker;

interface VistaGuardada {
  nombre: string;
  params: string;
}

function leerLocal(clave: string): string | null {
  try {
    return localStorage.getItem(clave);
  } catch {
    return null;
  }
}

function guardarLocal(clave: string, valor: string) {
  try {
    localStorage.setItem(clave, valor);
  } catch {
    /* almacenamiento no disponible */
  }
}

const SIN_VISTA = {
  soloAbiertas: false,
  soloEnCurso: false,
  soloSeguidas: false,
  soloParticipadas: false,
};

export function LicitacionesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filtros, setFiltros] = useState<FiltrosLicitaciones>(() =>
    filtrosDesdeParams(searchParams),
  );
  const [exportando, setExportando] = useState(false);
  const [montoDesde, setMontoDesde] = useState<number | null>(null);
  const [montoHasta, setMontoHasta] = useState<number | null>(null);
  const [ciudad, setCiudad] = useState('');
  const [respuestasDesde, setRespuestasDesde] = useState<number | null>(null);
  const [respuestasHasta, setRespuestasHasta] = useState<number | null>(null);
  const [filtrosAbiertos, setFiltrosAbiertos] = useState(false);
  const [resetKey, setResetKey] = useState(0);
  const [codigoAbierto, setCodigoAbierto] = useState<string | null>(null);
  const [filaActiva, setFilaActiva] = useState(-1);
  const [densidad, setDensidad] = useState<'comoda' | 'compacta'>(
    () => (leerLocal('licitdata-densidad') as 'comoda' | 'compacta') ?? 'comoda',
  );
  const ultimaSync = useUltimaSincronizacion();
  const horasSync = horasDesde(ultimaSync.data?.fin);
  const textoActualizacion = (
    <>
      Procesos de SECOP II con filtros, seguimiento y detalle documental.{' '}
      <span
        data-testid="ultima-sync"
        style={horasSync != null && horasSync > 36 ? { color: '#d97706' } : undefined}
        title={
          horasSync != null && horasSync > 36
            ? 'La última sincronización tiene más de 36 h; puede haber procesos sin actualizar.'
            : undefined
        }
      >
        {textoUltimaSync(ultimaSync.data?.fin)}
        {horasSync != null && horasSync > 36 ? ' ⚠ Desactualizado' : ''}
      </span>
    </>
  );
  const [vistas, setVistas] = useState<VistaGuardada[]>(() =>
    JSON.parse(leerLocal('licitdata-vistas') ?? '[]'),
  );
  const [nombreVista, setNombreVista] = useState<string | null>(null);
  const buscadorRef = useRef<InputRef>(null);

  const { data, isLoading, isFetching, isError, error } = useLicitaciones(filtros);
  const { data: catalogos } = useCatalogos();
  const seguimiento = useSeguimiento();
  const { message } = App.useApp();

  // Los filtros siguen a la URL: al cambiar los parámetros se recalculan en el
  // mismo render, sin pasar por un efecto.
  const [paramsPrevios, setParamsPrevios] = useState(searchParams);
  if (paramsPrevios !== searchParams) {
    setParamsPrevios(searchParams);
    setFiltros(filtrosDesdeParams(searchParams));
  }

  const aplicar = (siguientes: FiltrosLicitaciones) => {
    setFiltros(siguientes);
    setSearchParams(new URLSearchParams(construirParams(siguientes)));
  };

  const actualizar = (parcial: Partial<FiltrosLicitaciones>) =>
    aplicar({ ...filtros, ...parcial, page: 1 });

  const limpiar = () => {
    aplicar(filtrosIniciales);
    setMontoDesde(null);
    setMontoHasta(null);
    setCiudad('');
    setRespuestasDesde(null);
    setRespuestasHasta(null);
    setResetKey((valor) => valor + 1);
  };

  const filtrosActivos = [
    filtros.estados?.length,
    filtros.tipo,
    filtros.departamento,
    filtros.fechaDesde || filtros.fechaHasta,
    filtros.montoDesde != null || filtros.montoHasta != null,
    filtros.conFechaCierre,
    filtros.soloParticipadas,
    filtros.soloSeguidas,
    filtros.area,
    filtros.ciudad,
    filtros.respuestasDesde != null || filtros.respuestasHasta != null,
  ].filter(Boolean).length;

  const nombreTipo = useCallback(
    (codigo: string) =>
      catalogos?.tiposLicitacion.find((tipo) => tipo.codigo === codigo)?.nombre ?? codigo,
    [catalogos],
  );

  const vistaKpi: VistaKpi | null = filtros.soloSeguidas
    ? 'seguidas'
    : filtros.soloParticipadas
      ? 'participadas'
      : filtros.soloEnCurso
        ? 'en_curso'
        : filtros.soloAbiertas
          ? 'abiertas'
          : null;

  const elegirKpi = (v: VistaKpi) =>
    actualizar({
      ...SIN_VISTA,
      soloAbiertas: v === 'abiertas',
      soloEnCurso: v === 'en_curso',
      soloSeguidas: v === 'seguidas',
      soloParticipadas: v === 'participadas',
    });

  const nombreCatalogo = (
    lista: { codigo: string | number; nombre: string }[] | undefined,
    codigo: string | number,
  ) => lista?.find((item) => item.codigo === codigo)?.nombre ?? String(codigo);

  const chips: { key: string; label: string; quitar: () => void }[] = [
    ...filtros.estados.map((e) => ({
      key: `estado-${e}`,
      label: `Estado: ${nombreCatalogo(catalogos?.estadosLicitacion, e)}`,
      quitar: () => actualizar({ estados: filtros.estados.filter((x) => x !== e) }),
    })),
    ...(filtros.tipo
      ? [{ key: 'tipo', label: `Modalidad: ${nombreTipo(filtros.tipo)}`, quitar: () => actualizar({ tipo: undefined }) }]
      : []),
    ...(filtros.departamento
      ? [{
          key: 'dep',
          label: `Depto: ${nombreCatalogo(catalogos?.departamentos, filtros.departamento)}`,
          quitar: () => actualizar({ departamento: undefined }),
        }]
      : []),
    ...(filtros.area != null
      ? [{
          key: 'area',
          label: `Área: ${nombreCatalogo(catalogos?.areasNegocio, filtros.area)}`,
          quitar: () => actualizar({ area: undefined }),
        }]
      : []),
    ...(filtros.ciudad
      ? [{ key: 'ciudad', label: `Ciudad: ${filtros.ciudad}`, quitar: () => { setCiudad(''); actualizar({ ciudad: undefined }); } }]
      : []),
    ...(filtros.fechaDesde || filtros.fechaHasta
      ? [{
          key: 'fechas',
          label: `Publicado: ${filtros.fechaDesde ?? '…'} → ${filtros.fechaHasta ?? '…'}`,
          quitar: () => { setResetKey((v) => v + 1); actualizar({ fechaDesde: undefined, fechaHasta: undefined }); },
        }]
      : []),
    ...(filtros.montoDesde != null || filtros.montoHasta != null
      ? [{
          key: 'monto',
          label: `Monto: ${filtros.montoDesde ?? 0} – ${filtros.montoHasta ?? '∞'}`,
          quitar: () => { setMontoDesde(null); setMontoHasta(null); actualizar({ montoDesde: undefined, montoHasta: undefined }); },
        }]
      : []),
    ...(filtros.search
      ? [{ key: 'search', label: `Búsqueda: “${filtros.search}”`, quitar: () => { setResetKey((v) => v + 1); actualizar({ search: undefined }); } }]
      : []),
  ];

  const cambiarDensidad = (valor: 'comoda' | 'compacta') => {
    setDensidad(valor);
    guardarLocal('licitdata-densidad', valor);
  };

  const guardarVista = () => {
    const nombre = (nombreVista ?? '').trim();
    if (!nombre) return;
    const siguientes = [...vistas.filter((v) => v.nombre !== nombre), { nombre, params: construirParams(filtros) }];
    setVistas(siguientes);
    guardarLocal('licitdata-vistas', JSON.stringify(siguientes));
    setNombreVista(null);
    message.success(`Vista “${nombre}” guardada`);
  };

  const borrarVista = (nombre: string) => {
    const siguientes = vistas.filter((v) => v.nombre !== nombre);
    setVistas(siguientes);
    guardarLocal('licitdata-vistas', JSON.stringify(siguientes));
  };

  // La identidad de items debe ser estable: el efecto de teclado lo usa como dependencia.
  const items = useMemo(() => data?.items ?? [], [data]);

  const [datosPrevios, setDatosPrevios] = useState(data);
  if (datosPrevios !== data) {
    setDatosPrevios(data);
    setFilaActiva(-1);
  }

  useEffect(() => {
    const onKey = (evento: KeyboardEvent) => {
      const destino = evento.target as HTMLElement | null;
      if (destino && /^(INPUT|TEXTAREA|SELECT)$/.test(destino.tagName)) return;
      if (destino?.isContentEditable || evento.metaKey || evento.ctrlKey) return;
      if (codigoAbierto) return;
      if (evento.key === '/') {
        evento.preventDefault();
        buscadorRef.current?.focus();
      } else if (evento.key === 'j') {
        setFilaActiva((i) => Math.min(i + 1, items.length - 1));
      } else if (evento.key === 'k') {
        setFilaActiva((i) => Math.max(i - 1, 0));
      } else if (evento.key === 'Enter' && filaActiva >= 0 && items[filaActiva]) {
        setCodigoAbierto(items[filaActiva].codigoExterno);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [items, filaActiva, codigoAbierto]);

  const indiceAbierto = items.findIndex((i) => i.codigoExterno === codigoAbierto);

  const onExportar = async () => {
    setExportando(true);
    try {
      const blob = await exportarCsv(filtros);
      const url = URL.createObjectURL(blob);
      const enlace = document.createElement('a');
      enlace.href = url;
      enlace.download = 'licitaciones.csv';
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(url);
    } catch (caught) {
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible exportar',
      );
    } finally {
      setExportando(false);
    }
  };

  const toggleSeguimiento = useCallback(
    async (registro: LicitacionResumen) => {
      try {
        await seguimiento.mutateAsync({
          codigo: registro.codigoExterno,
          seguir: !registro.seguida,
        });
      } catch (caught) {
        message.error(
          caught instanceof ApiError ? caught.message : 'No fue posible actualizar',
        );
      }
    },
    // `seguimiento.mutateAsync` es estable; el objeto de la mutación no.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [message, seguimiento.mutateAsync],
  );

  // Las columnas se recreaban en cada render: eso rompía la memoización de
  // antd y repintaba todas las filas (cada una con su Tooltip y su Resaltado).
  const columns = useMemo<TableProps<LicitacionResumen>['columns']>(
    () => [
      {
        title: 'Código',
        dataIndex: 'codigoExterno',
        key: 'codigo_externo',

      },
      {
        title: 'Proceso',
        dataIndex: 'nombre',
        key: 'nombre',
        sorter: true,
        width: 460,
        render: (valor: string, registro) => (
          <div>
            <Tooltip title={valor} placement="topLeft" mouseEnterDelay={0.6}>
              <div className="cell-title">
                <Resaltado texto={valor} busqueda={filtros.search} />
              </div>
            </Tooltip>
            <div className="cell-subtitle">{registro.organismo ?? 'Sin entidad'}</div>
            {registro.participamos && (
              <Tag color="gold" style={{ marginTop: 4 }}>
                Participamos
              </Tag>
            )}
          </div>
        ),
      },
      {
        title: 'Presupuesto',
        dataIndex: 'montoEstimado',
        key: 'monto_estimado',
        width: 150,
        align: 'right',
        sorter: true,
        render: (valor: number | null, registro) =>
          formatMoney(valor, registro.monedaIso ?? 'COP'),
      },
      {
        title: 'Respuestas',
        dataIndex: 'respuestasCount',
        width: 110,
        align: 'center',
      },
      {
        title: 'Estado',
        dataIndex: 'estadoNombre',
        width: 190,
        render: (valor: string, registro) => (
          <StatusPill tono={estadoColor(registro.estadoCodigo)}>{valor}</StatusPill>
        ),
      },
      {
        title: 'Modalidad',
        dataIndex: 'tipoCodigo',
        width: 170,
        render: (valor: string) => <span className="cell-subtitle">{nombreTipo(valor)}</span>,
      },
      {
        title: 'Publicación',
        dataIndex: 'fechaPublicacion',
        key: 'fecha_publicacion',
        width: 130,
        sorter: true,
        render: (valor: string | null) => <span className="nowrap">{formatDate(valor)}</span>,
      },
      {
        title: 'Cierre',
        dataIndex: 'fechaCierre',
        key: 'fecha_cierre',
        width: 160,
        sorter: true,
        render: (valor: string | null, registro) => {
          const dias = diasParaCierre(valor);
          const etiqueta = etiquetaCierre(dias);
          return (
            <Space direction="vertical" size={2}>
              <span className="nowrap">{formatDate(valor)}</span>
              {registro.abierta && etiqueta && (
                <span className={`cierre cierre--${tonoCierre(dias)}`}>{etiqueta}</span>
              )}
            </Space>
          );
        },
      },
      {
        title: '',
        key: 'seguimiento',
        width: 56,
        fixed: 'right',
        render: (_, registro) => (
          <Button
            type="text"
            aria-label={registro.seguida ? 'Dejar de seguir' : 'Seguir'}
            icon={registro.seguida ? <StarFilled style={{ color: '#E30613' }} /> : <StarOutlined />}
            onClick={(event) => {
              event.stopPropagation();
              void toggleSeguimiento(registro);
            }}
          />
        ),
      },
    ],
    [filtros.search, nombreTipo, toggleSeguimiento],
  );

  const rowClassName = useCallback(
    (_registro: LicitacionResumen, indice: number) => (indice === filaActiva ? 'row-selected' : ''),
    [filaActiva],
  );

  const onRow = useCallback(
    (registro: LicitacionResumen) =>
      ({
        onClick: () => setCodigoAbierto(registro.codigoExterno),
        className: 'row-click',
        'data-testid': `row-${registro.codigoExterno}`,
      }) as React.HTMLAttributes<HTMLElement>,
    [],
  );

  const onTableChange: TableProps<LicitacionResumen>['onChange'] = useCallback<
    NonNullable<TableProps<LicitacionResumen>['onChange']>
  >(
    (_pagination, _filters, sorter) => {
      const orden = Array.isArray(sorter) ? sorter[0] : sorter;
      if (!orden?.order) return;
      const columna = orden.columnKey as SortBy | undefined;
      if (!columna) return;
      aplicar({
        ...filtros,
        sortBy: columna,
        sortDir: orden.order === 'ascend' ? 'asc' : 'desc',
        page: 1,
      });
    },
    // `aplicar` y `filtros` cambian con la URL; la identidad de la función no
    // importa para la tabla.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [filtros],
  );

  return (
    <div className="page page--wide">
      <PageHeader
        title="Licitaciones"
        description={textoActualizacion}
        actions={
          <>
<Space>
          <Button
            icon={<DownloadOutlined />}
            onClick={onExportar}
            loading={exportando}
           
          >
            Exportar CSV
          </Button>
          <Button icon={<ReloadOutlined />} onClick={limpiar}>
            Limpiar filtros
          </Button>
        </Space>
          </>
        }
      />

      <KpiStrip activa={vistaKpi} onSelect={elegirKpi} />

      <Card className="filters-card" size="small">
        <div className="filters-bar">
          <Tooltip title="Busca en nombre, descripción, entidad, código y referencia del proceso. Usa comillas para frases y —palabra para excluir. No busca dentro de documentos ni de oferentes.">
            <Input.Search
              key={`search-${resetKey}`}
              ref={buscadorRef}
              className="filters-bar__search"
              allowClear
              defaultValue={filtros.search}
              prefix={<SearchOutlined />}
              placeholder="Buscar por nombre, entidad, código o referencia  ( / )"
              onSearch={(valor) => actualizar({ search: valor })}
              enterButton="Buscar"
            />
          </Tooltip>
          <Badge count={filtrosActivos} size="small" color="#171717" offset={[-4, 4]}>
            <Button
              icon={<FilterOutlined />}
              type={filtrosAbiertos ? 'primary' : 'default'}
              ghost={filtrosAbiertos}
              onClick={() => setFiltrosAbiertos((valor) => !valor)}
            >
              Filtros
            </Button>
          </Badge>
        </div>

        {chips.length > 0 && (
          <div className="chips-row" data-testid="chips">
            {chips.map((chip) => (
              <Tag key={chip.key} closable onClose={chip.quitar} closeIcon={<CloseOutlined />}>
                {chip.label}
              </Tag>
            ))}
            <Button type="link" size="small" onClick={limpiar}>
              Limpiar todo
            </Button>
          </div>
        )}

        {filtrosAbiertos && (
        <div className="filters-advanced" data-testid="filtros-avanzados">
        <Row gutter={[12, 12]} align="middle">
          <Col xs={24} sm={12} lg={7}>
            <Select
              mode="multiple"
              allowClear
              maxTagCount="responsive"
              placeholder="Estado"
              style={{ width: '100%' }}
              value={filtros.estados}
              onChange={(estados: number[]) => actualizar({ estados })}
              options={(catalogos?.estadosLicitacion ?? []).map((estado) => ({
                value: estado.codigo,
                label: estado.nombre,
              }))}
            />
          </Col>
          <Col xs={24} sm={12} lg={7}>
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              placeholder="Modalidad"
              style={{ width: '100%' }}
              value={filtros.tipo}
              onChange={(tipo?: string) => actualizar({ tipo })}
              options={(catalogos?.tiposLicitacion ?? []).map((tipo) => ({
                value: tipo.codigo,
                label: tipo.nombre,
              }))}
            />
          </Col>

          <Col xs={24} sm={12} lg={7}>
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              placeholder="Departamento"
              style={{ width: '100%' }}
              value={filtros.departamento}
              onChange={(departamento?: string) => actualizar({ departamento })}
              options={(catalogos?.departamentos ?? []).map((departamento) => ({
                value: departamento.codigo,
                label: departamento.nombre,
              }))}
            />
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <RangePicker
              key={`fechas-${resetKey}`}
              style={{ width: '100%' }}
              format="YYYY-MM-DD"
              placeholder={['Publicado desde', 'hasta']}
              onChange={(_, cadenas) =>
                actualizar({
                  fechaDesde: cadenas[0] || undefined,
                  fechaHasta: cadenas[1] || undefined,
                })
              }
            />
          </Col>
          <Col xs={24} sm={12} lg={5}>
            <Space.Compact style={{ width: '100%' }}>
              <InputNumber
                style={{ width: '50%' }}
                placeholder="Monto desde"
                min={0}
                value={montoDesde}
                onChange={(valor) => setMontoDesde(valor)}
                onBlur={() => actualizar({ montoDesde: montoDesde ?? undefined })}
              />
              <InputNumber
                style={{ width: '50%' }}
                placeholder="hasta"
                min={0}
                value={montoHasta}
                onChange={(valor) => setMontoHasta(valor)}
                onBlur={() => actualizar({ montoHasta: montoHasta ?? undefined })}
              />
            </Space.Compact>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Space size={16} wrap>
              <span className="filter-inline">
                <Switch
                  size="small"
                  checked={filtros.conFechaCierre === true}
                  onChange={(valor) => actualizar({ conFechaCierre: valor })}
                />
                <Text type="secondary">Con cierre</Text>
              </span>
              <Checkbox
                checked={filtros.soloParticipadas}
                onChange={(evento) =>
                  actualizar({ soloParticipadas: evento.target.checked })
                }
              >
                Solo participadas
              </Checkbox>
              <Checkbox
                checked={filtros.soloSeguidas}
                onChange={(evento) =>
                  actualizar({ soloSeguidas: evento.target.checked })
                }
              >
                Mis seguidas
              </Checkbox>
            </Space>
          </Col>
        </Row>

        <Row gutter={[12, 12]} align="middle" style={{ marginTop: 12 }}>
          <Col xs={24} sm={12} lg={7}>
            <Select
              allowClear
              placeholder="Área de negocio"
              style={{ width: '100%' }}
              value={filtros.area}
              onChange={(area?: number) => actualizar({ area })}
              options={(catalogos?.areasNegocio ?? []).map((area) => ({
                value: area.codigo,
                label: area.nombre,
              }))}
            />
          </Col>
          <Col xs={24} sm={12} lg={7}>
            <Input
              allowClear
              placeholder="Ciudad"
              value={ciudad}
              onChange={(evento) => setCiudad(evento.target.value)}
              onPressEnter={() => actualizar({ ciudad: ciudad.trim() || undefined })}
              onBlur={() => actualizar({ ciudad: ciudad.trim() || undefined })}
            />
          </Col>
          <Col xs={24} sm={12} lg={10}>
            <Space.Compact style={{ width: '100%' }}>
              <InputNumber
                style={{ width: '50%' }}
                placeholder="Respuestas desde"
                min={0}
                value={respuestasDesde}
                onChange={(valor) => setRespuestasDesde(valor)}
                onBlur={() =>
                  actualizar({ respuestasDesde: respuestasDesde ?? undefined })
                }
              />
              <InputNumber
                style={{ width: '50%' }}
                placeholder="hasta"
                min={0}
                value={respuestasHasta}
                onChange={(valor) => setRespuestasHasta(valor)}
                onBlur={() =>
                  actualizar({ respuestasHasta: respuestasHasta ?? undefined })
                }
              />
            </Space.Compact>
          </Col>
        </Row>
        </div>
        )}
      </Card>

      <Card className="table-card" size="small">
        <div className="table-meta">
          <Space size={8}>
            <FilterOutlined />
            <Text type="secondary">
              {formatNumber(data?.totalRecords)} procesos
              {isFetching ? ' · actualizando…' : ''}
            </Text>
          </Space>
          <Space size={8}>
            <Dropdown
              trigger={['click']}
              menu={{
                items: [
                  ...vistas.map((v) => ({
                    key: `v-${v.nombre}`,
                    label: (
                      <span className="view-item">
                        <span>{v.nombre}</span>
                        <CloseOutlined
                          onClick={(e) => {
                            e.stopPropagation();
                            borrarVista(v.nombre);
                          }}
                        />
                      </span>
                    ),
                    onClick: () => {
                      aplicar(filtrosDesdeParams(new URLSearchParams(v.params)));
                      setResetKey((valor) => valor + 1);
                    },
                  })),
                  ...(vistas.length ? [{ type: 'divider' as const }] : []),
                  { key: 'guardar', label: 'Guardar vista actual…', onClick: () => setNombreVista('') },
                ],
              }}
            >
              <Button size="small" icon={<BookOutlined />}>
                Vistas{vistas.length ? ` (${vistas.length})` : ''}
              </Button>
            </Dropdown>
            <Segmented
              size="small"
              value={densidad}
              onChange={(v) => cambiarDensidad(v as 'comoda' | 'compacta')}
              options={[
                { label: 'Cómoda', value: 'comoda' },
                { label: 'Compacta', value: 'compacta' },
              ]}
            />
          </Space>
        </div>

        {isLoading && !data ? (
          <div className="skeleton-rows">
            <Skeleton active title={false} paragraph={{ rows: 8 }} />
          </div>
        ) : (
        <Table<LicitacionResumen>
          rowKey="id"
          size={densidad === 'compacta' ? 'small' : 'middle'}
          loading={isLoading}
          dataSource={items}
          columns={columns}
          onChange={onTableChange}
          scroll={{ x: 'max-content' }}
          className={densidad === 'compacta' ? 'density-compact' : undefined}
          locale={{
            emptyText: (
              <EmptyState
                icon={<InboxOutlined />}
                title={isError ? 'No fue posible cargar' : 'Sin resultados'}
                description={
                  isError
                    ? (error as Error)?.message
                    : 'Ningún proceso coincide con los filtros actuales.'
                }
                action={
                  !isError && (
                    <Button onClick={limpiar} icon={<ReloadOutlined />}>
                      Limpiar filtros
                    </Button>
                  )
                }
              />
            ),
          }}
          pagination={{
            current: filtros.page,
            pageSize: filtros.pageSize,
            total: data?.totalRecords ?? 0,
            showSizeChanger: true,
            pageSizeOptions: [10, 20, 50, 100],
            showTotal: (total) => `${formatNumber(total)} procesos`,
            onChange: (page, pageSize) => aplicar({ ...filtros, page, pageSize }),
          }}
          rowClassName={rowClassName}
          onRow={onRow}
        />
        )}
      </Card>

      <LicitacionDetalleDrawer
        codigo={codigoAbierto}
        onClose={() => setCodigoAbierto(null)}
        onPrev={
          indiceAbierto > 0
            ? () => setCodigoAbierto(items[indiceAbierto - 1].codigoExterno)
            : undefined
        }
        onNext={
          indiceAbierto >= 0 && indiceAbierto < items.length - 1
            ? () => setCodigoAbierto(items[indiceAbierto + 1].codigoExterno)
            : undefined
        }
      />

      <Modal
        open={nombreVista !== null}
        title="Guardar vista"
        okText="Guardar"
        cancelText="Cancelar"
        onOk={guardarVista}
        onCancel={() => setNombreVista(null)}
        destroyOnHidden
      >
        <Input
          autoFocus
          placeholder="Ej: Seguidas que cierran pronto"
          value={nombreVista ?? ''}
          onChange={(e) => setNombreVista(e.target.value)}
          onPressEnter={guardarVista}
          maxLength={60}
        />
      </Modal>
    </div>
  );
}

function horasDesde(fin?: string | null): number | null {
  return fin ? Math.floor((Date.now() - new Date(fin).getTime()) / 3_600_000) : null;
}

function textoUltimaSync(fin?: string | null): string {
  const horas = horasDesde(fin);
  if (!fin || horas == null) return 'Sin sincronizaciones registradas.';
  const cuando =
    horas < 1 ? 'hace menos de 1 h' : horas < 48 ? `hace ${horas} h` : `hace ${Math.floor(horas / 24)} días`;
  return `Actualizado ${cuando} (${new Date(fin).toLocaleString('es-CO')}).`;
}
