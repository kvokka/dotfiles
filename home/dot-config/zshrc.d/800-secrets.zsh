if [[ -n $AGENT_CONTEXT ]]; then
  # Project activation on cd can overwrite a placeholder and unset it on the way out.
  _with_model_key() { command "$@"; }
else
  mise_active fnox && eval "$(fnox activate zsh)"
  # A project can define a key with the same name as the owner's.
  _with_model_key() {
    fnox -c "$HOME/.config/fnox/config.toml" exec --replace --only MY_CLI_LLM_PROXY_API_KEY -- "$@"
  }
fi

aicommit2() { _with_model_key aicommit2 "$@"; }

cli_llm_proxy_models() {
  setopt localoptions pipefail
  # curl expands the header after launch so the key stays out of the argument list.
  _with_model_key curl --fail-with-body --max-time 30 --variable %MY_CLI_LLM_PROXY_API_KEY \
    --expand-header 'Authorization: Bearer {{MY_CLI_LLM_PROXY_API_KEY}}' "$MY_CLI_LLM_PROXY_URL/models" | jq
}
