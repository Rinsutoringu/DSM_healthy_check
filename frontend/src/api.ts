import type { ConnectionRequest, DiskSummary, DiskSmartReport, ProgressEvent, SavedConnection } from './types';

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) } });
  if (!response.ok) { const body = await response.text(); throw new Error(body || `请求失败（${response.status}）`); }
  return response.json() as Promise<T>;
}
export const api = {
  saved: () => request<SavedConnection[]>('/api/connection/saved'),
  deleteSaved: (name: string) => request<{ deleted: string }>(`/api/connection/saved/${encodeURIComponent(name)}`, { method: 'DELETE' }),
  test: (connection: ConnectionRequest) => request<{ success: boolean; message: string }>('/api/connection/test', { method: 'POST', body: JSON.stringify(connection) }),
  disks: (connection: ConnectionRequest) => request<{ disks: DiskSummary[] }>('/api/disks', { method: 'POST', body: JSON.stringify(connection) }),
  smart: (connection: ConnectionRequest, devices: string[] | null) => request<{ reports: DiskSmartReport[] }>('/api/smart/query', { method: 'POST', body: JSON.stringify({ connection, devices }) }),
};

export function openProgressSocket(onEvent: (event: ProgressEvent) => void, onClose?: () => void): WebSocket | null {
  if (!window.WebSocket) return null;
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const socket = new WebSocket(`${protocol}//${window.location.host}/ws`);
  socket.onopen = () => socket.send(JSON.stringify({ token: '' }));
  socket.onmessage = (event) => { try { onEvent(JSON.parse(event.data) as ProgressEvent); } catch { /* ignore malformed progress */ } };
  socket.onclose = () => onClose?.();
  socket.onerror = () => socket.close();
  return socket;
}
