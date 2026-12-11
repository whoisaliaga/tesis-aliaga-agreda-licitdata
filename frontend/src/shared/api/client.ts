/**
 * Cliente HTTP central.
 *
 * - Adjunta el access token en memoria.
 * - Ante un 401 intenta refrescar la sesión una sola vez y reintenta.
 * - Normaliza el envelope de error del backend.
 */
export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '';
const DEFAULT_TIMEOUT_MS = 15_000;
const AUTH_PREFIX = '/api/v1/auth/';

let accessToken: string | null = null;
let refreshHandler: (() => Promise<string | null>) | null = null;
let expiredHandler: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function setRefreshHandler(handler: (() => Promise<string | null>) | null): void {
  refreshHandler = handler;
}

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  expiredHandler = handler;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface RequestOptions {
  method?: string;
  body?: unknown;
  signal?: AbortSignal;
}

function buildHeaders(body: unknown): Record<string, string> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return headers;
}

async function parseError(response: Response): Promise<ApiError> {
  let code = 'http_error';
  let message = `Error ${response.status}`;
  let details: unknown;
  try {
    const body = await response.json();
    code = body?.error?.code ?? code;
    message = body?.error?.message ?? message;
    details = body?.error?.details;
  } catch {
    /* respuesta sin JSON */
  }
  return new ApiError(response.status, code, message, details);
}

async function execute<T>(
  path: string,
  options: RequestOptions,
  reintentado: boolean,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? 'GET',
      headers: buildHeaders(options.body),
      body:
        options.body === undefined || options.body instanceof FormData
          ? (options.body as BodyInit | undefined)
          : JSON.stringify(options.body),
      credentials: 'include',
      signal: options.signal ?? controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, 'timeout', 'La petición tardó demasiado');
    }
    throw new ApiError(0, 'network_error', 'No fue posible contactar el servidor');
  } finally {
    clearTimeout(timeout);
  }

  if (
    response.status === 401 &&
    !reintentado &&
    !path.startsWith(AUTH_PREFIX) &&
    refreshHandler
  ) {
    const nuevoToken = await refreshHandler();
    if (nuevoToken) return execute<T>(path, options, true);
    expiredHandler?.();
    throw new ApiError(401, 'unauthorized', 'Sesión expirada');
  }

  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  return execute<T>(path, { signal }, false);
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return execute<T>(path, { method: 'POST', body }, false);
}

export function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  return execute<T>(path, { method: 'PATCH', body }, false);
}

export function apiPut<T>(path: string, body?: unknown): Promise<T> {
  return execute<T>(path, { method: 'PUT', body }, false);
}

export function apiDelete<T>(path: string): Promise<T> {
  return execute<T>(path, { method: 'DELETE' }, false);
}

export async function apiBlob(path: string, reintentado = false): Promise<Blob> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: buildHeaders(undefined),
    credentials: 'include',
  });

  if (response.status === 401 && !reintentado && refreshHandler) {
    const nuevoToken = await refreshHandler();
    if (nuevoToken) return apiBlob(path, true);
    expiredHandler?.();
    throw new ApiError(401, 'unauthorized', 'Sesión expirada');
  }
  if (!response.ok) throw await parseError(response);
  return response.blob();
}

export async function apiUpload<T>(
  path: string,
  formData: FormData,
  reintentado = false,
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: buildHeaders(undefined),
    credentials: 'include',
    body: formData,
  });

  if (response.status === 401 && !reintentado && refreshHandler) {
    const nuevoToken = await refreshHandler();
    if (nuevoToken) return apiUpload<T>(path, formData, true);
    expiredHandler?.();
    throw new ApiError(401, 'unauthorized', 'Sesión expirada');
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
