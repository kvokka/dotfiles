[[ -z $AGENT_SESSION$AGENT_SERVER ]] && mise_active fnox && eval "$(fnox activate zsh)"

# The project may have its own fnox.toml. These commands use the owner's provider.
if [[ -z $AGENT_SESSION$AGENT_SERVER ]]; then
  aicommit2() {
    fnox -c "$HOME/.config/fnox/config.toml" exec --only MY_CLI_LLM_PROXY_API_KEY -- aicommit2 "$@"
  }
fi

cli_llm_proxy_models() {
  setopt localoptions pipefail
  local -a prefix
  if [[ -z $AGENT_SESSION$AGENT_SERVER ]]; then
    prefix=(fnox -c "$HOME/.config/fnox/config.toml" exec --only MY_CLI_LLM_PROXY_API_KEY --)
  fi
  # curl expands the header after launch so the key stays out of the argument list.
  "${prefix[@]}" curl --variable %MY_CLI_LLM_PROXY_API_KEY \
    --expand-header 'Authorization: Bearer {{MY_CLI_LLM_PROXY_API_KEY}}' "$MY_CLI_LLM_PROXY_URL/models" | jq
}
