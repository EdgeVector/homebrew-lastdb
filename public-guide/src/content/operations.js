import { HEALTH } from './apiExamples.js';

// Copyable commands shared by the operations pages and generated site guides.
export function setupAppCommand(name, next = false) {
  if (!/^[a-z0-9-]{1,40}$/.test(name)) throw new Error('Invalid registry name');
  return `lastdb setup --app ${name}${next ? ' --channel next' : ''} --non-interactive --json`;
}

export const QUICKSTART_CLAIM = 'Install LastDB, write your first record and read it back in under one minute.';

// Reviewed against LastDB 9ec213326 (setup.rs and dependency_install.rs).
export const APP_DEPENDENCY_NOTE = 'An app may require other apps. If setup returns needs_dependency_approval, review app.plan and repeat the same command with --accept-dependency-plan followed by the returned app.accept_dependency_plan hash. This approves that exact plan. If it changes, review the new plan before approving it. --non-interactive does not approve dependency changes.';

export const QUICKSTART = {
  install: 'brew install edgevector/lastdb/lastdb && lastdb setup --non-interactive --json',
  choose: 'lastdb app list',
  app: setupAppCommand('lastsecrets'),
};

export const OPERATION_COMMANDS = {
  installerAdopt: `sh install.sh --adopt-service homebrew.mxcl.lastdb`,
  health: `lastdb status\n${HEALTH}`,
  managedStatus: `lastdb upgrade --status`,
  managedUpgrade: `lastdb upgrade --check\nlastdb upgrade`,
  managedRollback: `lastdb upgrade --rollback`,
  serviceInstall: `lastdb service install`,
  adoptService: `lastdb service adopt --label homebrew.mxcl.lastdb`,
  snapshot: `lastdb cloud snapshot --wait`,
  connectBackup: `lastdb cloud connect --env prod`,
  restoreFresh: `(
  set -e
  printf 'Recovery phrase: ' >&2
  read -rs PHRASE
  printf '\\n' >&2
  printf '%s' "$PHRASE" | lastdb backup restore --recovery-phrase-stdin --env prod --into "$HOME/.lastdb-recovered" --json
)`,
  restore: `read -s RECOVERY_PHRASE\nprintf '\\n'\nprintf '%s' "$RECOVERY_PHRASE" | lastdb --data-dir "$HOME/.lastdb" cloud restore --recovery-phrase-stdin --into "$HOME/.lastdb-recovered"\nunset RECOVERY_PHRASE`,
  stopFreshServices: `(
set -e
domain="gui/$(id -u)"
for label in com.edgevector.lastdb-app-registry com.edgevector.lastdbd; do
  launchctl disable "$domain/$label"
  launchctl bootout "$domain/$label"
done
)`,
  resumeFreshServices: `(
set -e
domain="gui/$(id -u)"
for label in com.edgevector.lastdbd com.edgevector.lastdb-app-registry; do
  launchctl enable "$domain/$label"
  launchctl bootstrap "$domain" "$HOME/Library/LaunchAgents/$label.plist"
done
)`,
  uninstallFormula: `brew uninstall edgevector/lastdb/lastdb`,
};

export const OPERATIONS_GUIDES = [
  { path: '/docs/install', title: 'Install', summary: 'Start your database and choose an optional app.' },
  { path: '/start', title: 'Use LastDB', summary: 'Use Brain, LastSecrets, and MCP.' },
  { path: '/docs/upgrade', title: 'Upgrade', summary: 'Check, update, roll back, or adopt a managed service.' },
  { path: '/docs/backup-recovery', title: 'Backup and recovery', summary: 'Connect cloud backup and restore into a fresh home.' },
  { path: '/docs/node-health', title: 'Node health', summary: 'Check the socket and service before changing anything.' },
];
