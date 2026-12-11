# Check a project's documentation

Copy this example into a project once. The project owns its rules and builds its book from a clean checkout.
The commands below run from the project root.

## Add the checks

For a new setup, copy the configuration and the local Vale style. If the project already has rules or a book,
merge the settings and keep the existing checks.

```sh
cp ~/.config/docs-writing/vale.ini ~/.config/docs-writing/book.toml .
mkdir -p styles
cp -R ~/.config/docs-writing/styles/Guide styles/
```

Add Vale and mdBook to the project's mise tools. Use the GitHub backend for mdBook on Linux ARM64.

```sh
mise use vale github:rust-lang/mdBook
```

Commit the mise configuration, `vale.ini`, `styles/Guide/`, `book.toml` and the book sources. Ignore the
generated `/book/` directory. CI needs only the checkout and the tools on `PATH`. It reads no rules from a
developer's home directory and needs no `vale sync`.

## Build a small book

Create `docs/SUMMARY.md`. List the landing page first so its relative links also work at the root of the
built book.

```markdown
# Summary

[Reports](index.md)

- [Export a report](how-to/export.md)
```

Create `docs/index.md` with a link to the guide.

```markdown
# Reports

[Export a report](how-to/export.md)
```

Put the export instructions in `docs/how-to/export.md`. Run the following command in `docs:build`.

```sh
mdbook build
```

Follow **Export a report** from `book/index.html`. It should open `book/how-to/export.html`. A missing chapter
fails the build. Fix the path in `docs/SUMMARY.md` or supply the page. Keep private files outside `docs/`
because mdBook can copy assets into the output.

## Review the prose

In the project's `docs:check` task, run the build and check the Markdown with the repository's rules.

```sh
vale --no-global --config=vale.ini docs
```

Try “In order to export, set a filter as needed.” Expect warnings from `Guide.PlainWords` and
`Guide.Condition`. A more useful instruction would be “To export unpaid invoices, set **Status** to **Unpaid**.”
Review each warning in context. Warnings leave the exit status at zero. Errors still fail the check.

If Vale cannot find `Guide`, check that `styles/Guide/` sits beside `vale.ini` and contains the rule files.
Put product terminology in a separate style, such as `styles/Product/`, and add it to
`BasedOnStyles = Guide, Product` after the rules exist.
