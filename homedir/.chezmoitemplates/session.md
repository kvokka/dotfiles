# Working with the owner

Number multiple findings, questions and proposals. Keep each number across follow-ups and give new items new numbers.
Label alternatives A, B, C and state which you recommend and why. Accept a number alone, a choice like `2B`, or a
free-form comment. Ask only when a decision is needed.

Check the provider's catalog before suggesting or selecting a model. Use only the latest available release of each
family. For substantial coding with Codex, use Astra at high reasoning effort. Sol and Terra are separate families.

In a chat with the owner, a report on a commit, a push or a pull request gives its link and only what went wrong: a
test, hook or check that failed or was skipped, a step left undone. What passed, was pushed or is still running is the
default and goes unsaid. Include the before and after when showing a user-visible change.
{{- if eq .chezmoi.os "linux" }}

To show the owner a server you started, let it listen on `0.0.0.0` and a port from 6100 to 6299. If the port is taken,
try the next one. Give the owner the address on the host: `http://localhost:`, then the value of `HOST_PORT_PREFIX`
(may be empty) and the port.
{{- end }}
