# Add documentation checks to a project

Work at the project root. The project owns the checks. Only setup reads these samples.
Keep existing pins, styles, vocabulary, build paths and required checks. Merge corresponding entries
in place. Do not overwrite a file or add a second task for a check the project already runs.

## Install the tools

For a new English project, pin Vale for prose and Lychee for local links. Copy the style into the repository.

```sh
mise use --path mise.toml --pin vale@latest lychee@latest
cp ~/.config/docs-writing/vale.ini .
mkdir -p styles
cp -R ~/.config/docs-writing/styles/Guide styles/
```

For an existing project, install only missing tools and use the project's mise file. Resolve floating
requests to exact versions. Keep product rules in their own style and include it in `BasedOnStyles`.
Use the project's language rules for other languages. CI reads no global Vale settings and needs no
`vale sync` for the bundled style.

For a book, install mdBook with the GitHub backend, which also works on Linux ARM64. The
[chapter check](chapters.py) uses Python 3. Pin it if the project does not provide it.

```sh
mise use --path mise.toml --pin github:rust-lang/mdBook@latest python@latest
cp ~/.config/docs-writing/book.toml ~/.config/docs-writing/chapters.py .
```

Keep `create-missing = false`. Ignore the build directory (`/book/` by default). Keep private data,
logs and engineering evidence outside `docs/` because mdBook can copy assets into the output.
For an existing book, merge the preprocessor into the project's build. Check the source paths
mdBook reads from `SUMMARY.md` before rendering. A chapter called `guides/README.md` renders as
`guides/index.html`, and mdBook can generate `print.html` even when `print.md` is missing from the list.

## Connect the gate

Merge [tasks.toml](tasks.toml) into the project's `mise.toml`. The sample assumes a README, an English
book in `docs/` and contributor guides in `engineering/`.

- Set the input paths to the project's real files. Keep the shipped skill glob so new skills enter the
  check. Adapt the rendered paths to the project's output directory. The sample checks local links and
  anchors offline, including contributor links.
- Without a book, omit `docs:build`, its dependency in `docs:check` and the book checks after the source
  link check. Vale starts with `AGENTS.md` and picks up the README and shipped skills as they appear.
  Add the build and rendered checks with the first book.
- Use the sample `ci` only for a new gate. Extend an existing gate in its own runner, preserving commands,
  dependencies, time limits and failure reporting. Include `docs:check` once. Run the same gate in
  PR CI with the project's mise tools. Include documentation changes in its path filters.
- If the gate already runs Lychee over all Markdown via prek, reuse that source check. Keep the book
  navigation and rendered HTML checks in `docs:check`. The global fallback hook alone checks only staged
  Markdown and does not run in a clean CI checkout.

## Verify a clean checkout

Include the tools, tasks, local styles, settings, sources and supporting files in the change.
During installation, exercise the external gate in a clean checkout with the project's configuration
alone. Verify from its log that `mise run ci` or the equivalent runs `docs:check` once. Keep generated
output out of git. In a review loop the writer checks the affected path and examples within budget.
Leave lint and full checks to the workflow or hosted CI.

For a book, follow the README link to `docs/SUMMARY.md`. List `index.md` first.

```markdown
# Summary

[Reports](index.md)

- [Export a report](how-to/export.md)
```

For example, link to `[Export a report](how-to/export.md#save)` in `docs/index.md`. Follow the link
from `book/index.html`. It should open the **Save** heading in `book/how-to/export.html`.
In a disposable copy, break the link's anchor and confirm
that the gate fails. A missing chapter must fail the build without creating a file.
Check that adding an unlisted `docs/print.md` fails and listing a nested `README.md` passes.

Try “In order to export, set a filter as needed.” Expect warnings from `Guide.PlainWords` and
`Guide.Condition`. A more useful instruction would be “To export unpaid invoices, set **Status** to **Unpaid**.”
Warnings are advisory under the bundled rules. Errors fail the check. Preserve stricter project rules.
