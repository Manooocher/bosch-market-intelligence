// No frontend test may reach an external network. fetch, XMLHttpRequest and axios all end in
// net.Socket.connect, before the host name is looked up. The attempt ends there like a refused
// connection, and afterEach fails the test even when the code under test swallowed the error.
import net from 'node:net';
import { afterEach } from 'vitest';

// A proxy on this machine is loopback, and would forward requests to the outside unseen.
for (const name of Object.keys(process.env)) if (/_proxy$/i.test(name)) delete process.env[name];

const nextTurn = setImmediate; // the real one, also when a test uses fake timers
const attempts: string[] = [];
export const takeAttempts = () => attempts.splice(0);

const connect = net.Socket.prototype.connect as (...args: unknown[]) => net.Socket;
net.Socket.prototype.connect = function (this: net.Socket, ...args: unknown[]) {
  // Node passes (options), (port, host), (path) or, internally, an array that starts with the options.
  const [first, second] = args.flat();
  const options = typeof first === 'object' ? (first as { host?: string }) : { host: second };
  const host = typeof options.host === 'string' ? options.host : 'localhost';
  if (/^(localhost|127(\.\d+){3}|\[?::1\]?)$/i.test(host)) return connect.apply(this, args);
  attempts.push(host);
  nextTurn(() => this.destroy(new Error(`Blocked by the test network guard: ${host}`)));
  return this;
} as typeof net.Socket.prototype.connect;

afterEach(async () => {
  await new Promise<void>((resolve) => nextTurn(resolve)); // for a request that the test did not await
  const hosts = takeAttempts();
  if (hosts.length > 0) throw new Error(`Tried to reach an external network: ${hosts.join(', ')}`);
});
