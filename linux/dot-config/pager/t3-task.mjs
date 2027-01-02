// Gives the pager its webhook task in T3 and saves the address (engineering/docs/pager.md of the dotfiles).
//
//   bun ~/.config/pager/t3-task.mjs   `dotfiles-pager` runs it each time T3 or the pager comes up
//
// T3 has no command for its scheduled tasks, so this speaks the protocol of its web interface. Other versions may change
// it: then this fails, and the pager says so in Telegram.
import { spawnSync } from "node:child_process";
import { mkdirSync, renameSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

const T3 = "http://127.0.0.1:3773"; // the ready_port in mise/config.devcontainer.toml
const PROTOCOL = "2";
const PROJECT = join(homedir(), ".dotfiles");
const ADDRESS = join(homedir(), ".local/state/pager/t3-hook"); // the url_file of alertmanager.yml
const SECONDS = 20;
const ID = "scheduled-task:dotfiles-pager"; // the same each time, so that a repeat changes the task instead of adding one
const TASK = {
  id: ID,
  title: "Pager",
  prompt: `Alert {{body.groupLabels.alertname}} for {{body.groupLabels.where}}: {{body.commonAnnotations.summary}}
Before anything else, run \`dotfiles-pager thread <alert> <where>\` with these two names. The message to the owner waits for it.
Then follow the section "When an alert starts you" of engineering/docs/pager.md.`,
  schedule: { type: "webhook" },
  threadId: null,
  threadMode: "new_thread",
  workspaceStrategy: { type: "worktree", baseRef: "master", startFromOrigin: true },
  runtimeMode: "full-access",
  interactionMode: "default",
};
// What the owner may change in the settings of T3.
const DEFAULTS = { enabled: true, modelSelection: { instanceId: "claudeAgent", model: "claude-opus-5-6" } };

function t3(...args) {
  const { status, stdout, stderr, error } = spawnSync("t3", args, { encoding: "utf8", timeout: SECONDS * 1000 });
  if (status === 0) return stdout.trim();
  throw new Error(`\`t3 ${args[0]} ${args[1]}\`: ${error?.message ?? stderr.replace(/\s+/g, " ").trim().slice(0, 300)}`);
}

async function request(path, options) {
  const reply = await fetch(T3 + path, { ...options, signal: AbortSignal.timeout(SECONDS * 1000) });
  if (!reply.ok) throw new Error(`T3 answered ${reply.status} to ${path}`);
  return reply.json();
}

async function projectId(headers) {
  const find = async () => {
    const { projects } = await request("/api/orchestration/shell", { headers: { ...headers, "x-t3-orchestration-protocol": PROTOCOL } });
    return projects.find((project) => project.workspaceRoot === PROJECT && !project.archivedAt)?.id;
  };
  const id = await find();
  if (id) return id;
  t3("project", "add", PROJECT);
  return (await find()) ?? Promise.reject(new Error(`T3 does not list the project ${PROJECT}`));
}

/** Calls methods of T3 one after the other. Each answers with its first value. */
async function connect(headers) {
  const { ticket } = await request("/api/auth/websocket-ticket", { method: "POST", headers });
  const socket = new WebSocket(`${T3.replace("http", "ws")}/ws?${new URLSearchParams({ orchestrationProtocol: PROTOCOL, wsTicket: ticket })}`);
  let answer, fail, calls = 0;
  const within = (start) =>
    new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`T3 did not answer in ${SECONDS} seconds`)), SECONDS * 1000);
      answer = (value) => (clearTimeout(timer), resolve(value));
      fail = (reason) => (clearTimeout(timer), reject(new Error(reason)));
      start?.();
    });
  socket.onclose = ({ code }) => fail(`T3 closed the connection with code ${code}`);
  socket.onmessage = ({ data }) => {
    for (const message of [JSON.parse(data)].flat()) {
      if (message._tag === "Ping") socket.send(JSON.stringify({ _tag: "Pong" }));
      if (message.requestId !== String(calls)) continue;
      if (message._tag === "Chunk") answer(message.values[0]);
      if (message._tag === "Exit" && message.exit._tag === "Success") answer(message.exit.value);
      if (message._tag === "Exit" && message.exit._tag === "Failure") fail(`T3 refused: ${JSON.stringify(message.exit.cause).slice(0, 300)}`);
    }
  };
  const opened = within();
  socket.onopen = () => answer();
  await opened;
  return (tag, payload) => within(() => socket.send(JSON.stringify({ _tag: "Request", id: String(++calls), tag, payload, headers: [] })));
}

async function main() {
  const scopes = ["orchestration:read", "orchestration:operate"].flatMap((scope) => ["--scope", scope]);
  const token = t3("auth", "session", "issue", ...scopes, "--ttl", "1m", "--label", "dotfiles-pager", "--token-only");
  const headers = { authorization: `Bearer ${token}` };
  const project = await projectId(headers);
  const call = await connect(headers);
  const { enabled, modelSelection } = (await call("scheduledTasks.subscribe", {})).tasks.find(({ id }) => id === ID) ?? DEFAULTS;
  const { task } = await call("scheduledTasks.upsert", { ...TASK, projectId: project, enabled, modelSelection });
  mkdirSync(dirname(ADDRESS), { recursive: true, mode: 0o700 });
  // The address holds a secret: who knows it can start agents.
  writeFileSync(`${ADDRESS}.new`, T3 + task.webhook.path, { mode: 0o600 });
  renameSync(`${ADDRESS}.new`, ADDRESS);
}

try {
  await main();
  process.exit(0); // the connection would keep it running
} catch (error) {
  console.error(`t3-task: ${error.message}`);
  process.exit(1);
}
