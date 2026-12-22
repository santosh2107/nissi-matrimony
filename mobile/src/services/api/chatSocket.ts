import { ChatCommand, ChatEvent, SocketStatus } from './chatTypes';
import { API_BASE_URL } from './config';
import { getAccessToken, refreshSession } from './session';

/** The server closes with this code when the token is missing or no longer valid. */
const CLOSE_UNAUTHORIZED = 4401;
const PING_EVERY_MS = 25000;
const RETRY_MAX_MS = 30000;

export function chatSocketUrl(base: string = API_BASE_URL): string {
  return `${base.replace(/^http/, 'ws').replace(/\/$/, '')}/ws/chat`;
}

/** The parts of WebSocket this client uses, so tests can pass a fake. */
export interface SocketLike {
  onopen: (() => void) | null;
  onmessage: ((event: { data: unknown }) => void) | null;
  onclose: ((event: { code: number }) => void) | null;
  onerror: (() => void) | null;
  send(data: string): void;
  close(): void;
}

type SocketFactory = (url: string) => SocketLike;

const defaultFactory: SocketFactory = url =>
  new WebSocket(url) as unknown as SocketLike;

/**
 * The live chat connection. It signs in with the first frame, so the token
 * never appears in a URL; reconnects with growing waits; and keeps the member
 * shown online with a ping. After a reconnect, screens catch up through the API.
 */
export class ChatSocket {
  status: SocketStatus = 'offline';
  private socket: SocketLike | null = null;
  private running = false;
  private attempts = 0;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private pingTimer: ReturnType<typeof setInterval> | null = null;
  private readonly listeners = new Set<(event: ChatEvent) => void>();
  private readonly statusListeners = new Set<(status: SocketStatus) => void>();

  constructor(private readonly factory: SocketFactory = defaultFactory) {}

  subscribe(listener: (event: ChatEvent) => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  onStatus(listener: (status: SocketStatus) => void): () => void {
    this.statusListeners.add(listener);
    return () => this.statusListeners.delete(listener);
  }

  start(): void {
    if (this.running) {
      return;
    }
    this.running = true;
    this.attempts = 0;
    this.open();
  }

  stop(): void {
    this.running = false;
    this.clearTimers();
    const socket = this.socket;
    this.socket = null;
    socket?.close();
    this.setStatus('offline');
  }

  /** Sends when connected; returns false otherwise, so the caller can use the API. */
  send(command: ChatCommand): boolean {
    if (this.status !== 'online' || !this.socket) {
      return false;
    }
    this.socket.send(JSON.stringify(command));
    return true;
  }

  private open(): void {
    const token = getAccessToken();
    if (!token) {
      this.retry();
      return;
    }
    this.setStatus('connecting');
    const socket = this.factory(chatSocketUrl());
    this.socket = socket;
    socket.onopen = () => socket.send(JSON.stringify({ type: 'auth', token }));
    socket.onmessage = ({ data }) => {
      let event: ChatEvent;
      try {
        event = JSON.parse(String(data));
      } catch {
        return;
      }
      if (event.type === 'ready') {
        this.attempts = 0;
        this.setStatus('online');
        this.startPing();
      }
      this.listeners.forEach(listener => listener(event));
    };
    socket.onerror = () => undefined; // A close event follows.
    socket.onclose = ({ code }) => {
      if (this.socket !== socket) {
        return;
      }
      this.socket = null;
      this.clearTimers();
      this.setStatus('offline');
      if (!this.running) {
        return;
      }
      if (code === CLOSE_UNAUTHORIZED) {
        // The access token expired: get a new one, or stop if the session ended.
        refreshSession()
          .then(tokens => (tokens ? this.retry(0) : this.stop()))
          .catch(() => this.retry());
        return;
      }
      this.retry();
    };
  }

  private retry(delay?: number): void {
    if (!this.running) {
      return;
    }
    const wait =
      delay ?? Math.min(1000 * 2 ** Math.min(this.attempts, 5), RETRY_MAX_MS);
    this.attempts += 1;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null;
      if (this.running && !this.socket) {
        this.open();
      }
    }, wait);
  }

  private startPing(): void {
    this.pingTimer = setInterval(
      () => this.send({ type: 'ping' }),
      PING_EVERY_MS,
    );
  }

  private clearTimers(): void {
    if (this.retryTimer) {
      clearTimeout(this.retryTimer);
      this.retryTimer = null;
    }
    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  private setStatus(status: SocketStatus): void {
    if (this.status !== status) {
      this.status = status;
      this.statusListeners.forEach(listener => listener(status));
    }
  }
}
