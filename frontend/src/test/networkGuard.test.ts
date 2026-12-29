import axios from 'axios';
import { describe, expect, it } from 'vitest';
import { takeAttempts } from './networkGuard';

describe.each([
  ['fetch', (url: string) => fetch(url)],
  ['axios', (url: string) => axios.get(url)],
])('network guard: %s', (_, request) => {
  it.each(['http://192.0.2.1/', 'https://192.0.2.1/', 'http://blocked.example/'])('blocks %s', async (url) => {
    await expect(request(url)).rejects.toThrow();
    expect(takeAttempts()).toEqual([new URL(url).hostname]);
  });

  it.fails('fails a test that swallows the error', async () => {
    await request('http://192.0.2.1/').catch(() => undefined);
  });

  it.fails('fails a test that does not wait for the request', () => {
    request('http://192.0.2.1/').catch(() => undefined);
  });
});

it('allows loopback', async () => {
  await expect(fetch('http://127.0.0.1:9999/')).rejects.toThrow(); // refused by the machine, not by the guard
  expect(takeAttempts()).toEqual([]);
});
