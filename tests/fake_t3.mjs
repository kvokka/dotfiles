// Answers t3-task.mjs as T3 0.1.18 did on 2027-01-02, refusals included: bun tests/fake_t3.mjs <state file> <workspace>
import { readFileSync, writeFileSync } from "node:fs";

const [file, workspace] = process.argv.slice(2);
const read = () => JSON.parse(readFileSync(file, "utf8")); // { token, projects, tasks }, which the test and its `t3` change too
const HOOK = "/api/hooks/scheduled-task%3Adotfiles-pager/synthetic";
const KEYS = ["title", "prompt", "enabled", "schedule", "projectId", "workspaceStrategy", "modelSelection", "runtimeMode", "interactionMode"];

const server = Bun.serve({
  port: 0,
  hostname: "127.0.0.1",
  async fetch(request, server) {
    const { pathname, searchParams } = new URL(request.url);
    const signed = request.headers.get("authorization") === `Bearer ${read().token}`;
    if (pathname === "/api/auth/websocket-ticket" && request.method === "POST") {
      return signed ? Response.json({ ticket: "a ticket & more" }) : new Response("", { status: 401 });
    }
    if (pathname === "/api/orchestration/shell") {
      if (request.headers.get("x-t3-orchestration-protocol") !== "2") return new Response("", { status: 400 });
      const projects = read().projects.map((id) => ({ id, workspaceRoot: workspace, archivedAt: null }));
      return signed ? Response.json({ projects }) : new Response("", { status: 401 });
    }
    if (pathname === "/ws") {
      if (searchParams.get("orchestrationProtocol") !== "2") return new Response("", { status: 426 });
      if (searchParams.get("wsTicket") !== "a ticket & more") return new Response("", { status: 401 });
      return server.upgrade(request) ? undefined : new Response("", { status: 400 });
    }
    return new Response("", { status: 404 });
  },
  websocket: {
    message(socket, data) {
      const { _tag, id: requestId, tag, payload } = JSON.parse(data);
      if (_tag !== "Request") return;
      const state = read();
      const exit = (exit) => socket.send(JSON.stringify({ _tag: "Exit", requestId, exit }));
      if (tag === "scheduledTasks.subscribe") {
        socket.send(JSON.stringify({ _tag: "Ping" }));
        return socket.send(JSON.stringify({ _tag: "Chunk", requestId, values: [{ tasks: state.tasks, timeZone: "UTC" }] }));
      }
      const missing = KEYS.find((key) => payload[key] === undefined);
      if (tag !== "scheduledTasks.upsert" || missing) {
        return exit({ _tag: "Failure", cause: [{ _tag: "Die", defect: `Missing key\n  at ["${missing}"]` }] });
      }
      const task = { ...payload, webhook: { path: HOOK, url: null, hasSecret: false } };
      writeFileSync(file, JSON.stringify({ ...state, tasks: [...state.tasks.filter(({ id }) => id !== task.id), task] }));
      exit({ _tag: "Success", value: { task } });
    },
  },
});
console.log(server.port);
