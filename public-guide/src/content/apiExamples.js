// Copyable examples for the strict app API contract (app API version 2).
// Reviewed against EdgeVector/lastdb#2461 (branch kanban/strict-api-contract).
export const OWNER_SOCKET = '$HOME/.lastdb/owner.sock';
// The node home is $LASTDB_HOME when set, else ~/.lastdb. There is no older socket name.
const socketSetup = name => `socket="\${LASTDB_HOME:-$HOME/.lastdb}/${name}"`;
export const HEALTH = `${socketSetup('owner.sock')}
curl --fail --silent --show-error --unix-socket "$socket" http://localhost/health`;

export const SCHEMA_DECLARE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/api/apps/declare-schema \\
  -H 'Content-Type: application/json' \\
  -d '{"app_id":"notes","schema":{"name":"notes/Note","schema_type":"Hash","record_keys":{"primary":{"kind":"hash"},"alternates":{}},"fields":["id","title","body"],"field_types":{"id":"String","title":"String","body":"String"},"field_descriptions":{"id":"Note id","title":"Title","body":"Note text"},"field_versions":{"id":1,"title":1,"body":1}}}'`;

export const CLI_READ_ONE = `echo '{"reads":[{"schema":"notes/Note","key":{"hash":"n1"}}]}' | lastdb read`;

export const READ_ONE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/read \\
  -H 'Content-Type: application/json' \\
  -d '{"reads":[{"schema":"notes/Note","key":{"hash":"n1"}}]}'`;

export const WRITE_CREATE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"create","key":{"hash":"n1"},"record":{"id":"n1","title":"First note","body":"Hello"}}]}'`;

export const WRITE_REPLACE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"replace","key":{"hash":"n1"},"revision":"REVISION_FROM_READ","record":{"id":"n1","title":"Revised title","body":"Updated text"}}]}'`;

export const WRITE_INLINE_FILE = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/write \\
  -H 'Content-Type: application/json' \\
  -d '{"mutations":[{"schema":"notes/Note","op":"create","key":{"hash":"n2"},"record":{"id":"n2","title":"Note with attachment","body":"Hello"},"inline_file":{"path":"/Users/me/notes/diagram.png","name":"diagram.png","media_type":"image/png"}}]}'`;

export const LIST_KEYS = `${socketSetup('owner.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/read \\
  -H 'Content-Type: application/json' \\
  -d '{"reads":[{"schema":"notes/Note","keys_only":true,"limit":100}]}'`;

export const APP_SOCKET_READ = `# Run inside the managed app launch; use the supplied socket and app ID.
curl --fail-with-body --unix-socket "\${LASTDB_SOCKET_PATH:?App launcher socket required}" \\
  -X POST http://localhost/v1/read \\
  -H 'Content-Type: application/json' \\
  -H "X-LastDB-App: \${LASTDB_APP:?App launcher identity required}" \\
  -d '{"reads":[{"schema":"notes/Note","key":{"hash":"n1"}}]}'`;

export const SHARE_GRANT = `${socketSetup('apps.sock')}
curl --fail-with-body --unix-socket "$socket" \\
  -X POST http://localhost/v1/x/databases \\
  -H 'X-LastDB-App: family-owner' \\
  -H 'Content-Type: application/json' \\
  -d '{"action":"grant","database":"family-notes","grantee":"RECIPIENT_64_CHAR_NODE_KEY_HEX","role":"submit","period_ms":86400000,"renew_until_ms":RENEWAL_END_UNIX_MS}'`;

export const PUBLISH_MANIFEST = `{
  "app_id": "notes-app",
  "version": "1.0.0",
  "app_api_version": 2,
  "metadata": { "display_name": "Notes", "description": "A local notes app" },
  "dependencies": {},
  "install": {
    "links": [{ "source": "bin/notes", "command": "notes" }],
    "probe": [{ "argv": ["notes", "--version"] }]
  },
  "schemas": [
    {
      "name": "Note",
      "schema_type": "Hash",
      "record_keys": { "primary": { "kind": "hash" }, "alternates": {} },
      "fields": ["id", "title", "body"],
      "field_types": { "id": "String", "title": "String", "body": "String" },
      "field_descriptions": { "id": "Note id", "title": "Title", "body": "Note text" },
      "field_versions": { "id": 1, "title": 1, "body": 1 }
    }
  ],
  "access": { "read": ["notes-app/Note"], "write": ["notes-app/Note"], "extensions": [] }
}`;
