import { cpSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const project = resolve(fileURLToPath(new URL('..', import.meta.url)));
const output = resolve(project, '.next/standalone');
if (!existsSync(resolve(output, 'server.js'))) {
  throw new Error('Build ECG Insight first with npm run build.');
}
cpSync(resolve(project, '.next/static'), resolve(output, '.next/static'), { recursive: true });
cpSync(resolve(project, 'public'), resolve(output, 'public'), { recursive: true });
process.env.HOSTNAME = '127.0.0.1';
process.env.PORT ||= '3000';
await import(pathToFileURL(resolve(output, 'server.js')).href);
