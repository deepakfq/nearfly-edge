// NearFly Edge for JavaScript. Needs Node 18 or newer and NearFly Edge running on the same computer.
import { readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';

export class NearFlyError extends Error { constructor(message, status) { super(message); this.name = 'NearFlyError'; this.status = status; } }
const wait = (ms, signal) => new Promise((ok) => { const t = setTimeout(ok, ms); signal?.addEventListener('abort', () => { clearTimeout(t); ok(); }, { once: true }); });

export class NearFlyEdge {
  #url; #token;
  constructor({ url, token }) { this.#url = url.replace(/\/$/, ''); this.#token = token; }

  /** Finds the NearFly Edge of this computer. Give `url` and `token` yourself to skip that. */
  static async connect({ dir = process.env.NEARFLY_EDGE_DIR || join(homedir(), '.nearfly-edge'), url, token, key } = {}) {
    try { token ??= (await readFile(join(dir, 'token'), 'utf8')).trim(); url ??= `http://127.0.0.1:${(await readFile(join(dir, 'port'), 'utf8')).trim()}`; }
    catch { throw new NearFlyError('NearFly Edge has not run on this computer yet. Start it: nearfly-edge run'); }
    const e = new NearFlyEdge({ url, token }); await e.status(); if (key) await e.useKey(key); return e;
  }
  async #call(method, path, body) {
    let r;
    try { r = await fetch(this.#url + path, { method, headers: { Authorization: `Bearer ${this.#token}`, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) }, body: body === undefined ? undefined : JSON.stringify(body) }); }
    catch { throw new NearFlyError('NearFly Edge is not running. Start it: nearfly-edge run'); }
    const d = await r.json().catch(() => ({})); if (!r.ok) throw new NearFlyError(d.error || `NearFly Edge answered ${r.status}`, r.status); return d;
  }
  status() { return this.#call('GET', '/v1/status'); }

  /** Send one reading. It is on disk when this returns, and goes to every paired device now or when it is back. */
  async send(stream, value, { at, id } = {}) { return (await this.#call('POST', '/v1/readings', { stream, value, at: at instanceof Date ? at.getTime() : at, id })).ids[0]; }
  /** Up to 500 at once: [{ stream, value, at?, id? }] */
  async sendMany(list) { return (await this.#call('POST', '/v1/readings', list.map((r) => ({ ...r, at: r.at instanceof Date ? r.at.getTime() : r.at })))).ids; }
  async readings({ stream, after = 0, limit = 100 } = {}) { const q = new URLSearchParams({ after, limit }); if (stream) q.set('stream', stream); return (await this.#call('GET', `/v1/readings?${q}`)).readings; }

  /** Everything that happens: { event, data }. Goes on by itself after a break. */
  async *events({ stream, after, signal } = {}) {
    let last = after; let pause = 500;
    while (!signal?.aborted) {
      try {
        const q = new URLSearchParams(last === undefined ? {} : { after: last }); if (stream) q.set('stream', stream);
        const r = await fetch(`${this.#url}/v1/events?${q}`, { headers: { Authorization: `Bearer ${this.#token}` }, signal });
        if (r.status === 401 || r.status === 403) throw new NearFlyError('The token is wrong', r.status);
        if (!r.ok) throw new Error(String(r.status));
        pause = 500; let rest = ''; const dec = new TextDecoder();
        for await (const part of r.body) {
          rest += dec.decode(part, { stream: true }); let i; let again = false;
          while ((i = rest.indexOf('\n\n')) >= 0) {
            const block = rest.slice(0, i); rest = rest.slice(i + 2); let event = 'message'; let data = '';
            for (const l of block.split('\n')) { if (l.startsWith('event:')) event = l.slice(6).trim(); else if (l.startsWith('data:')) data += l.slice(5).trimStart(); }
            if (!data) continue;
            if (event === 'missed') { again = true; break; }
            const d = JSON.parse(data);
            // `start` says where this began, so a break before the first reading leaves no gap either
            if (event === 'start') { last ??= d.seq; continue; }
            if (event === 'reading') last = Math.max(last ?? 0, d.seq); yield { event, data: d };
          }
          if (again) break;
        }
      } catch (e) { if (signal?.aborted) return; if (e instanceof NearFlyError) throw e; }
      await wait(pause, signal); pause = Math.min(pause * 2, 10_000);
    }
  }
  /** Readings as they come, from now on. `after`: start behind the last `seq` you have handled (0 = from the beginning), and none is missed. */
  async *watch(o = {}) { for await (const { event, data } of this.events(o)) if (event === 'reading') yield data; }

  async devices() { return (await this.#call('GET', '/v1/devices')).devices; }
  forget(id) { return this.#call('DELETE', `/v1/devices/${encodeURIComponent(id)}`); }
  /** Let another NearFly Edge ask to pair. */
  openPairing(seconds = 120) { return this.#call('POST', '/v1/pairing/open', { seconds }); }
  async pair(device) { return (await this.#call('POST', '/v1/pairing', { device })).id; }
  /** [{ id, name, digits }]: show the digits on both devices and ask a person whether they are the same. */
  async pairings() { return (await this.#call('GET', '/v1/pairing')).pairings; }
  /** Use a NearFly key, so paired computers on other networks are reached too. Edge keeps it; give it once. */
  useKey(key, { url } = {}) { return this.#call('POST', '/v1/cloud', { key, url }); }
  dropKey() { return this.#call('DELETE', '/v1/cloud'); }
  /** { on, connected, send, read, code, why? }: `code` is what the other computer types to pair with this one */
  cloud() { return this.#call('GET', '/v1/cloud'); }
  /** Pair with a computer anywhere by its code. Do the same on the other one with this one's code. */
  pairCode(code) { return this.#call('POST', '/v1/pairing/code', { code }); }
  answerPairing(id, same) { return this.#call('POST', `/v1/pairing/${encodeURIComponent(id)}`, { same }); }
}
