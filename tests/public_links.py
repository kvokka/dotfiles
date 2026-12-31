"""Print the public link rules for fnox. Exit 0 on success."""

from string import ascii_lowercase

# A service route can look just like /owner/repository. Keep account, login,
# organization and administration pages out even when the client has cookies.
# These are exclusions, not a directory of accounts or a list of every site page.
ACCOUNT = """
account accounts admin api auth authorize billing join login logout new notifications
oauth organizations orgs password payments security session sessions settings signup
sso tokens user users
""".split()
# GitHub also serves device login, app installation and organization management.
# https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps
GITHUB = ACCOUNT + """
apps codespaces copilot dashboard device enterprise enterprises installations
integrations invitations marketplace password_reset sponsors
""".split()
# Keep Hub resources and authentication separate from public model cards.
# https://huggingface.co/docs/hub/api
HUB = ACCOUNT + "datasets endpoints inference models reset-password spaces".split()


def owners(names, *, root=True):
    """Compile 'one segment except these names' to fnox's positive glob alternatives."""
    # Each branch accepts a shorter name, or continues until the first difference.
    # A percent escape could spell the next reserved letter. Reject it there.
    letters = "".join(sorted({name[0] for name in names if name}))
    if root:
        allowed = "".join(c for c in ascii_lowercase if c not in letters)
        first = "0-9" + allowed + allowed.upper()
    else:
        first = "!%" + letters + letters.upper()
    choices = [f"[{first}]*"]
    for letter in letters:
        char = f"[{letter}{letter.upper()}]"
        rest = [name[1:] for name in names if name.startswith(letter)]
        if "" not in rest:
            choices.append(char)
        choices.append(char + owners(rest, root=False))
    return "{" + ",".join(choices) + "}" if letters else choices[0]


def public_rules():
    pages = {
        "github.com": [
            "/",
            "/" + owners(GITHUB) + "/{?*,?*/,?*/tree/?*,?*/tree/?*/**,?*/blob/?*/?*,?*/blob/?*/?*/**}",
        ],
        "huggingface.co": [
            "/", "/api/models", "/api/models/?*/?*", "/blog/?*/?*",
            "/" + owners(HUB) + "/{?*,?*/,?*/tree/?*}",
        ],
    }
    return [{"secret": "PUBLIC_LINK", "domain": domain, "methods": ["GET"], "paths": paths}
            for domain, paths in pages.items()]


if __name__ == "__main__":
    for rule in public_rules():
        print(f'  {{ secret = "{rule["secret"]}", domain = "{rule["domain"]}", methods = ["GET"], paths = [')
        for path in rule["paths"]:
            print(f'    "{path}",')
        print("  ] },")
