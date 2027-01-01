"""Check the coder's startup hook and plugin together on Claude Code's first request."""

import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "tests/t3_trial"))
from clients import endpoint, environment
from run import ID, configure, package, strings


def check(home):
    work = home / "work"
    for directory in (work, home / ".claude", home / "tmp"):
        directory.mkdir()
    source = home / "source"
    package(source, None)
    profile = json.loads(Path("home/dot-t3/claude-coder/settings.json").read_text())
    # The local trial supplies the only marketplace, plugin and credentials.
    profile.pop("extraKnownMarketplaces")
    profile["enabledPlugins"] = {ID: profile["enabledPlugins"][ID]}
    profile["permissions"].pop("defaultMode")  # Incompatible with the trial's environment scrubbing.
    settings = home / "settings.json"
    settings.write_text(json.dumps(profile))
    inputs = []

    def observe(request):
        text = "\n".join(strings(request["messages"]))
        if "profile trial" in text:
            inputs.append(text)

    with endpoint(observe) as url:
        env = environment(home, url)
        configure("claude", source, work, env, False)
        answer = subprocess.run(["claude", "--settings", settings, "-p", "[EP: coder]\nReply OK to profile trial."],
                                env=env, cwd=work, capture_output=True)
    command = profile["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    echo, message = shlex.split(command)
    assert echo == "echo" and message and not answer.returncode
    assert inputs and message in inputs[0] and "engineering-principles" in inputs[0]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder).resolve())
