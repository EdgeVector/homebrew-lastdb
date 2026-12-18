// Install a tap-owned consumer through the released binary's signed catalog path.
// The ephemeral registry is confined to this invocation. Nothing is published.
import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { strict as assert } from 'node:assert';

assert.equal(process.env.GITHUB_ACTIONS, 'true');
assert.equal(process.platform, 'darwin');
assert.equal(process.arch, 'arm64');
const [cli, root] = process.argv.slice(2);
const app = 'tap-notes';
const version = '0.1.0';
const source = join(root, 'source');
const origin = 'https://github.com/lastdb-ci/' + app + '.git';
const env = { ...process.env, GIT_CONFIG_GLOBAL: join(root, 'gitconfig'),
  GIT_CONFIG_NOSYSTEM: '1', GIT_TERMINAL_PROMPT: '0', GIT_ALLOW_PROTOCOL: 'file' };
delete env.GH_TOKEN;
delete env.GITHUB_TOKEN;
function run(program, ...args) {
  return execFileSync(program, args, { cwd: source, env, timeout: 180000,
    stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8' }).trim();
}
const git = (...args) => run('git', ...args);
const encode = bytes => bytes.toString('base64');
const digest = bytes => createHash('sha256').update(bytes).digest();
const bytes = object => Buffer.from(JSON.stringify(object));
const key = () => generateKeyPairSync('ed25519');
const rawKey = pair => Buffer.from(pair.publicKey.export({format: 'jwk'}).x, 'base64url');
function signature(pair, kind, payload) {
  const message = Buffer.concat([Buffer.from(kind + '\0'), digest(payload)]);
  return encode(sign(null, message, pair.privateKey));
}

mkdirSync(source);
mkdirSync(join(source, 'bin'));
const launcher = 'bin/' + app;
const schema = app + '/Note';
const manifest = {
  app_id: app, version, app_api_version: 6, source: origin, audience: 'public',
  metadata: { display_name: 'Tap Notes', description: 'Notes installed with the tap.' },
  access: { read: [schema], write: [schema], extensions: [] },
  schemas: [{
    name: 'Note', purpose_statement: 'Store a note by its identifier.',
    record_keys: { primary: { kind: 'hash' } },
    fields: { text: { type: 'string', description: 'Note text.' } }
  }],
  install: {
    links: [{ source: launcher, command: app }],
    probe: [{ argv: ['./' + launcher, '--version'], timeout_ms: 10000 }]
  }
};
writeFileSync(join(source, launcher), '#!/bin/sh\nset -eu\n[ "$1" = --version ]\necho "tap-notes 0.1.0"\n', {mode: 0o755});
const path = join(source, 'lastdb-app.json');
writeFileSync(path, bytes(manifest));
git('init', '-q');
git('remote', 'add', 'origin', origin);
git('add', '--', 'lastdb-app.json', launcher);
git('-c', 'user.name=Tap CI', '-c', 'user.email=tap@example.invalid', 'commit', '-qm', version);
const sha = git('rev-parse', 'HEAD');
const release = JSON.parse(run(cli, 'app', 'publish', '--manifest', path, '--channel', 'next', '--dry-run', '--json'));
assert.equal(release.ok, true);
const listing = release.listing;
assert.equal(listing.app_id, app);
assert.equal(listing.app_version, version);
assert.equal(listing.sha, sha);
assert.equal(listing.source, origin);
assert.deepEqual(listing.dependencies ?? {}, {});
git('config', '--global', 'url.' + pathToFileURL(source).href + '.insteadOf', origin);

// The package accepts signed stable listings from a local DEV index. Scope
// both keys to the runner and sign the precise statement being installed.
const publisher = key(), registry = key();
const channel = 'stable';
const statement = bytes({ ...listing, kind: 'app.release', channel });
const now = new Date();
const row = {
  statement: encode(statement), publisher_key: encode(rawKey(publisher)),
  publisher_sig: signature(publisher, 'app.release', statement),
  publisher_account: 'tap-qualification', status: 'listed', published_at: now.toISOString()
};
const payload = bytes({
  kind: 'registry.list', channel, api_version: listing.api_version,
  generated_at: now.toISOString(), expires_at: new Date(now.getTime() + 86400000).toISOString(),
  environment: 'dev', seq: 1, apps: [row], releases: [row]
});
const index = join(root, 'index');
const directory = join(index, channel, 'api', String(listing.api_version));
mkdirSync(directory, {recursive: true});
const keyId = digest(rawKey(registry)).toString('hex');
writeFileSync(join(directory, 'releases.signed.json'), bytes({
  payload: encode(payload), signature: { alg: 'ed25519', key_id: keyId,
    payload_sha256: digest(payload).toString('hex'), sig: signature(registry, 'registry.list', payload) }
}));
env.LASTDB_DEV_ENVIRONMENTS_JSON = JSON.stringify({registry_list_keys: [encode(rawKey(registry))]});
run(cli, 'app', 'install', app, '--env', 'dev', '--channel', channel,
    '--index', index, '--accept-install', '--json');
const result = JSON.parse(run(cli, 'app', 'status', app, '--check', '--json'));
const [item] = result.items;
assert.equal(item.receipt.trust, 'pinned');
assert.equal(item.receipt.trust_key, keyId);
assert.equal(item.receipt.sha, sha);
assert.equal(item.installed_release, sha);
assert.equal(item.state, 'current');
assert.equal(item.probe, null);
console.log(sha);
