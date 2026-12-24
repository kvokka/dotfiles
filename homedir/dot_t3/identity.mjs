// The identity by which the clients and T3 Connect know the T3 of this container, kept outside its `home` volume:
//
//   node ~/.t3/identity.mjs save      put it into fnox, by hand after each `t3 connect`
//   node ~/.t3/identity.mjs restore   give it to a T3 that has none yet; the daemon `t3` does so before each start
//
// fnox holds one for each environment, under its name, which is the hostname. README.md, "Environments and new
// volumes", says what an identity holds and why.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { homedir, hostname } from "node:os";
import { join } from "node:path";

const NAME = hostname();
const SECRET = NAME.toUpperCase().replace(/[^A-Z0-9]/g, "_").replace(/^(?=\d)/, "_");
const PROFILE = ["--profile", "t3"]; // a profile of their own: `fnox exec` gives them to no agent
const USERDATA = join(homedir(), ".t3/userdata");
const ID = join(USERDATA, "environment-id");
const file = (name) => join(USERDATA, "secrets", `${name}.bin`);
// What T3 needs to recover its tunnel by the link's own credential, without the account's sign-in.
const LINK = [
  "cloud-link-ed25519-key-pair",
  "cloud-relay-url",
  "cloud-relay-issuer",
  "cloud-relay-environment-credential",
  "cloud-mint-ed25519-public-key",
  "cloud-endpoint-runtime-config",
  "cloud-linked-user-id",
];
// With this mark of `t3 connect`, T3 links itself anew after a restart, which revokes the saved credential.
const RELINKS = "cloud-cli-desired-link";
const REVOKED = "cloud-link-revoked";

const run = (command, args, input = "") => {
  const { status, stdout, stderr, error } = spawnSync(command, args, { input, encoding: "utf8", timeout: 30_000 });
  if (status === 0) return stdout.trim();
  throw new Error(`\`${command} ${args[0]}\`: ${error?.message ?? stderr.replace(/\s+/g, " ").trim().slice(0, 300)}`);
};

function save() {
  if (existsSync(file(REVOKED))) throw new Error("T3 Connect has revoked this link: run `t3 connect`, then save again");
  const missing = [ID, ...LINK.map(file)].filter((path) => !existsSync(path));
  if (missing.length) throw new Error(`run \`t3 connect\`, then save again: T3 has no ${missing.join(", ")}`);
  const config = run("chezmoi", ["source-path", join(homedir(), ".config/fnox/config.toml")]);
  rmSync(file(RELINKS), { force: true });
  const identity = {
    environmentId: readFileSync(ID, "utf8").trim(),
    link: Object.fromEntries(LINK.map((name) => [name, readFileSync(file(name), "utf8")])),
  };
  run("fnox", ["set", SECRET, "--config", config, ...PROFILE, "--provider", "age_agent"], JSON.stringify(identity));
  console.log(`identity: ${NAME} is saved, encrypted, as ${SECRET} in ${config}. Commit that file.`);
}

function parsed(secret) {
  try {
    const { environmentId, link } = JSON.parse(secret);
    if (/^[0-9a-f-]{36}$/.test(environmentId) && LINK.every((name) => typeof link[name] === "string" && link[name])) {
      return { environmentId, link };
    }
  } catch {
    // said below, without the value
  }
  throw new Error(`${SECRET} of fnox is not what \`save\` writes`);
}

function restore() {
  if (existsSync(ID)) return;
  const { environmentId, link } = parsed(run("fnox", ["get", SECRET, ...PROFILE]));
  mkdirSync(join(USERDATA, "secrets"), { recursive: true, mode: 0o700 });
  for (const name of LINK) writeFileSync(file(name), link[name], { mode: 0o600 });
  // Last and at once: with it T3 has its identity.
  writeFileSync(`${ID}.restored`, `${environmentId}\n`);
  renameSync(`${ID}.restored`, ID);
  console.log(`identity: ${NAME} is restored from fnox`);
}

const command = { save, restore }[process.argv[2]];
try {
  if (!command) throw new Error("usage: node ~/.t3/identity.mjs save | restore");
  command();
} catch (error) {
  console.error(`identity: ${error.message}`);
  if (command === restore) console.error(`identity: nothing is restored for ${NAME}: T3 starts as a new environment`);
  process.exitCode = 1;
}
