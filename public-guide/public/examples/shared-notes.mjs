import { connect, PermissionDeniedError } from '@lastdb/app-sdk';
import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { setTimeout as pause } from 'node:timers/promises';

// Each dev exec supplies a different local socket and the same org database ID.
async function participant(action) {
  const database = process.env.LASTDB_DEV_DATABASE_ID;
  if (!database || !process.env.LASTDB_SOCKET_PATH) throw Error('Use a dev org session');
  const db = connect({ appId: 'devdemo' });
  const item = { database, schema: 'devdemo/Note', key: { hash: 'note' } };
  if (action === 'declare') return db.databasesDeclareSchemaAction({
    database, action: 'declare_schema', app_id: 'devdemo',
    schema: {
      name: 'Note', descriptive_name: 'Note', purpose_statement: 'Share a note.',
      schema_type: 'Hash', record_keys: { primary: { kind: 'hash' }, alternates: {} },
      fields: ['text'], field_types: { text: 'String' }, field_descriptions: { text: 'Note text.' }
    }
  });
  if (action === 'read') {
    const { results: [result] } = await db.read({ reads: [item] });
    if (!('records' in result)) throw Error(JSON.stringify(result));
    return result.records;
  }
  if (action !== 'write') throw Error('Unknown action');
  try {
    return await db.write({ mutations: [{ ...item, op: 'create', record: { text: 'Hello from the writer' } }] });
  } catch (error) {
    if (error instanceof PermissionDeniedError) return { denied: true };
    throw error;
  }
}

async function waitFor(description, ready) {
  const deadline = Date.now() + 120_000;
  let cause;
  do {
    try { if (ready()) return; } catch (error) { cause = error; }
    await pause(1000);
  } while (Date.now() < deadline);
  throw Error('Timed out waiting for ' + description, { cause });
}

async function walkthrough() {
  const session = 'notes-' + randomUUID().slice(0, 8);
  const dev = (...args) => execFileSync('lastdb', ['dev', '--session', session, ...args], {
    encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe']
  });
  const app = (role, ...args) => JSON.parse(dev('exec', role, '--', process.execPath,
    fileURLToPath(import.meta.url), ...args));
  console.log('Starting local session ' + session);
  dev('up', '--preset', 'org');
  try {
    app('owner', 'declare');
    await waitFor('the schema', () =>
      app('writer', 'read').length === 0 && app('reader', 'read').length === 0);
    if (!app('reader', 'write').denied) throw Error('Reader write was not refused');
    console.log('Reader write refused.');
    dev('stop', 'owner');
    // Org writers hold write: the note commits on the writer's own stream.
    const applied = app('writer', 'write');
    if (applied.status !== 'applied') throw Error('Expected a direct write: ' + JSON.stringify(applied));
    const note = record => record[0]?.record.text === 'Hello from the writer';
    await waitFor('the reader while the owner is offline', () => note(app('reader', 'read')));
    console.log('Writer applied the note while the owner is offline. Reader folded it.');
    dev('start', 'owner');
    await waitFor('the owner to read the record', () => note(app('owner', 'read')));
    console.log('Owner read the note after restart.');
  } finally {
    dev('down');
  }
}

if (process.argv[2]) console.log(JSON.stringify(await participant(...process.argv.slice(2))));
else await walkthrough();
