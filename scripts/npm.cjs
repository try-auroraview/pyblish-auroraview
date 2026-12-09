// Use npm bundled with the vx-selected Node, including for lifecycle scripts.
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const directory = path.dirname(process.execPath);
const candidates = [path.join(directory, 'node_modules/npm/bin/npm-cli.js'),
  path.join(directory, '../lib/node_modules/npm/bin/npm-cli.js')];
const npm = candidates.find(file => fs.existsSync(file));
if (!npm) throw new Error('The selected Node installation must include npm');
const keys = Object.keys(process.env).filter(key => key.toLowerCase() === 'path');
const env = { ...process.env };
const previous = keys.map(key => env[key]).filter(Boolean).join(path.delimiter);
for (const key of keys) delete env[key];
env[process.platform === 'win32' ? 'Path' : 'PATH'] = directory + path.delimiter + previous;
const result = spawnSync(process.execPath, [npm, ...process.argv.slice(2)], {
  stdio: 'inherit', env,
});
process.exit(result.status ?? 1);
