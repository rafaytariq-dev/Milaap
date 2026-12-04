/** Locating and running the backend from Playwright (server start-up and global setup). */
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

export const backendDir = resolve(import.meta.dirname, '../../backend');

const venvPython =
  process.platform === 'win32'
    ? resolve(backendDir, '.venv/Scripts/python.exe')
    : resolve(backendDir, '.venv/bin/python');

export const backendPython =
  process.env.BACKEND_PYTHON ?? (existsSync(venvPython) ? venvPython : 'python');

/** Run `python -m <module> ...args` in backend/, writing `stdin` to it; throws on failure. */
export function runBackendModule(module: string, args: string[], stdin = ''): string {
  const result = spawnSync(backendPython, ['-m', module, ...args], {
    cwd: backendDir,
    input: stdin,
    encoding: 'utf-8',
    timeout: 120_000,
  });
  if (result.status !== 0) {
    throw new Error(
      `python -m ${module} failed (exit ${String(result.status)}):\n${result.stderr || String(result.error)}`,
    );
  }
  return result.stdout;
}
