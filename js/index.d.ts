export interface Reading<T = unknown> { id: string; stream: string; at: number; value: T; from?: string; seq: number }
export interface Device { id: string; name: string; paired: boolean; here: boolean; waiting?: number; canPair?: boolean; app?: string }
export interface Pairing { id: string; device: string; name: string; digits: string }
export interface WatchOptions { stream?: string; after?: number; signal?: AbortSignal }
export class NearFlyError extends Error { status?: number }
export class NearFlyEdge {
  constructor(o: { url: string; token: string });
  static connect(o?: { dir?: string; url?: string; token?: string }): Promise<NearFlyEdge>;
  status(): Promise<{ name: string; id: string; version: string; address: string; readings: number; network: boolean | null }>;
  send(stream: string, value: unknown, o?: { at?: number | Date; id?: string }): Promise<string>;
  sendMany(list: Array<{ stream: string; value: unknown; at?: number | Date; id?: string }>): Promise<string[]>;
  readings<T = unknown>(o?: { stream?: string; after?: number; limit?: number }): Promise<Reading<T>[]>;
  events(o?: WatchOptions): AsyncGenerator<{ event: string; data: any }>;
  watch<T = unknown>(o?: WatchOptions): AsyncGenerator<Reading<T>>;
  devices(): Promise<Device[]>;
  forget(id: string): Promise<{ ok: true }>;
  openPairing(seconds?: number): Promise<{ until: number }>;
  pair(device: string): Promise<string>;
  pairings(): Promise<Pairing[]>;
  answerPairing(id: string, same: boolean): Promise<{ ok: true }>;
}
