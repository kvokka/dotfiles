// The identity by which the clients and T3 Connect know this T3 environment, kept outside the `home` volume:
//
//   node ~/.t3/identity.mjs save      put it into fnox, by hand after each `t3 connect`
//   node ~/.t3/identity.mjs restore   give it to a T3 that has none yet; the daemon `t3` does so before each start
//
// It is the secret T3_ENVIRONMENT of fnox. README.md, "A new volume", says what it holds and why.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const SECRET = "T3_ENVIRONMENT";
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

const fail = (message) => {
  console.error(`identity: ${message}`);
  process.exit(1);
};
const run = (command, args, input) => {
  try {
    return execFileSync(command, args, { input, encoding: "utf8", stdio: ["pipe", "pipe", "inherit"] }).trim();
  } catch {
    return fail(`\`${command} ${args[0]}\` failed, see above`);
  }
};

function save() {
  if (existsSync(file(REVOKED))) fail("T3 Connect has revoked this link: run `t3 connect`, then save again");
  const missing = [ID, ...LINK.map(file)].filter((path) => !existsSync(path));
  if (missing.length) fail(`T3 Connect is not linked: run \`t3 connect\`, then save again. Missing: ${missing.join(", ")}`);
  const config = run("chezmoi", ["source-path", join(homedir(), ".config/fnox/config.toml")]);
  rmSync(file(RELINKS), { force: true });
  const identity = {
    environmentId: readFileSync(ID, "utf8").trim(),
    link: Object.fromEntries(LINK.map((name) => [name, readFileSync(file(name), "utf8")])),
  };
  run("fnox", ["set", SECRET, "--config", config, "--profile", "agent"], JSON.stringify(identity));
  console.log(`identity: saved, encrypted, as ${SECRET} in ${config}. Commit that file.`);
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
  return fail(`${SECRET} of fnox is not what \`save\` writes: run it again where T3 Connect works`);
}

function restore() {
  if (existsSync(ID)) return;
  const secret = run("fnox", ["get", SECRET]);
  if (!secret) {
    console.error(`identity: fnox has no ${SECRET}, so T3 starts as a new environment (~/.t3/README.md, "A new volume")`);
    return;
  }
  const { environmentId, link } = parsed(secret);
  mkdirSync(join(USERDATA, "secrets"), { recursive: true, mode: 0o700 });
  for (const name of LINK) writeFileSync(file(name), link[name], { mode: 0o600 });
  // Last and at once: with it T3 has its identity, and a restore that stopped before runs again.
  writeFileSync(`${ID}.restored`, `${environmentId}\n`);
  renameSync(`${ID}.restored`, ID);
  console.log("identity: restored from fnox");
}

const command = { save, restore }[process.argv[2]];
if (!command) fail("usage: node ~/.t3/identity.mjs save | restore");
command();
