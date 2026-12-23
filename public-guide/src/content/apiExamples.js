// The tap's own sample commands for a first record. The hosted proof runs only
// these local commands. They need not match the website's wording; the website
// proves its published commands itself.
export const OWNER_API_PREFIX = '/api/v2/';
export const CURRENT_APP_PREFIX = '/app/v6/';
export const OWNER_SOCKET = '$HOME/.lastdb/owner.sock';
// Socket rename reviewed at 2ca4a26b5. Keep older releases usable in the tutorial.
const socketSetup = name => name === 'owner.sock' ? `socket="$HOME/.lastdb/owner.sock"
[ -S "$socket" ] || socket="$HOME/.lastdb/folddb.sock"
[ -S "$socket" ] || socket="$HOME/.lastdb/data/folddb.sock"` : `socket="$HOME/.lastdb/${name}"
[ -S "$socket" ] || socket="$HOME/.lastdb/data/${name}"`;
export const HEALTH = `${socketSetup('owner.sock')}
curl --fail --silent --show-error --unix-socket "$socket" http://localhost/health`;

export const SCHEMA_DECLARE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${OWNER_API_PREFIX}apps/declare-schema \\
  -H 'Content-Type: application/json' \\
  -d '{"app_id":"notes","schema":{"name":"notes/Note","record_keys":{"primary":{"kind":"hash"}},"fields":{"id":{"type":"string","description":"Note id"},"title":{"type":"string","description":"Title"},"body":{"type":"string","description":"Note text"}}}}'`;

export const CLI_READ_ONE = `printf '%s\\n' '{"reads":[{"kind":"key","schema":"notes/Note","key":{"hash":"n1"}}]}' | lastdb read`;

export const READ_ONE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}read \\
  -H 'Content-Type: application/json' \\
  -d '{"reads":[{"kind":"key","schema":"notes/Note","key":{"hash":"n1"}}]}'`;

export const WRITE_CREATE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"create","key":{"hash":"n1"},"record":{"id":"n1","title":"First note","body":"Hello"}}]}'`;

export const WRITE_REPLACE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"replace","key":{"hash":"n1"},"revision":"REVISION_FROM_READ","record":{"id":"n1","title":"Revised title","body":"Updated text"}}]}'`;

export const WRITE_INLINE_FILE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"create","key":{"hash":"n2"},"record":{"id":"n2","title":"Note with attachment","body":"Hello"},"inline_file":{"path":"/Users/me/notes/diagram.png","name":"diagram.png","media_type":"image/png"}}]}'`;

export const LIST_KEYS = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}read \\
  -H 'Content-Type: application/json' \\
  -d '{"reads":[{"kind":"key_list","schema":"notes/Note","limit":100}]}'`;

export const APP_SOCKET_READ = `# Run inside the managed app launch; use the supplied socket and app ID.
curl --fail-with-body --unix-socket "\${LASTDB_SOCKET_PATH:?App launcher socket required}" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}read \\
  -H 'Content-Type: application/json' \\
  -H "X-LastDB-App: \${LASTDB_APP:?App launcher identity required}" \\
  -d '{"reads":[{"kind":"key","schema":"notes/Note","key":{"hash":"n1"}}]}'`;

export const SHARE_GRANT = `${socketSetup('apps.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost${CURRENT_APP_PREFIX}x/databases \\
  -H 'X-LastDB-App: family-owner' \\
  -H 'Content-Type: application/json' \\
  -d '{"action":"grant","database":"family-notes","grantee":"0000000000000000000000000000000000000000000000000000000000000000","role":"submit","period_ms":86400000,"renew_until_ms":1798761600000}'`;

export const PUBLISH_MANIFEST = `{
  "app_id": "notes-app",
  "app_api_version": 6,
  "version": "1.0.0",
  "description": "A local notes app",
  "dependencies": {},
  "schemas": [
    {
      "name": "Note",
      "record_keys": { "primary": { "kind": "hash" } },
      "fields": {
        "id": { "type": "string", "description": "Note id" },
        "title": { "type": "string", "description": "Title" },
        "body": { "type": "string", "description": "Note text" }
      }
    }
  ],
  "access": { "read": ["notes-app/Note"], "write": ["notes-app/Note"], "extensions": [] }
}`;


// Preserve the exact 0.23 examples for an older home, including after rollback.
export const LEGACY_SCHEMA_DECLARE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/api/apps/declare-schema \\
  -H 'Content-Type: application/json' \\
  -d '{"app_id":"notes","schema":{"name":"notes/Note","schema_type":"Hash","record_keys":{"primary":{"kind":"hash"},"alternates":{}},"fields":["id","title","body"],"field_types":{"id":"String","title":"String","body":"String"},"field_descriptions":{"id":"Note id","title":"Title","body":"Note text"},"field_versions":{"id":1,"title":1,"body":1}}}'`;

export const LEGACY_CLI_READ_ONE = 'lastdb get notes/Note --key-hash n1 --json';

export const LEGACY_READ_ONE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/read \\
  -H 'Content-Type: application/json' \\
  -d '{"reads":[{"schema":"notes/Note","key":{"hash":"n1"}}]}'`;

export const LEGACY_WRITE_CREATE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"create","key":{"hash":"n1"},"record":{"id":"n1","title":"First note","body":"Hello"}}]}'`;
