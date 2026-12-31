if [[ "$TERM_PROGRAM" != "Apple_Terminal" ]] && mise_active oh-my-posh; then
  eval "$(oh-my-posh init zsh --config ~/.config/oh-my-posh/config.toml)"
fi
