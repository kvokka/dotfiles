# t3 takes ~0.7 s to print its completions, so they are cached per t3 version.
if mise_active t3; then
  t3_comp="${XDG_CACHE_HOME:-$HOME/.cache}/zsh/t3-completions-${${commands[t3]:A}:h:t}.zsh"
  if [[ ! -s $t3_comp ]]; then
    mkdir -p "${t3_comp:h}"
    t3 --completions zsh >| "$t3_comp.$$" && mv "$t3_comp.$$" "$t3_comp"
  fi
  [[ ! -s $t3_comp ]] || source "$t3_comp"
  unset t3_comp
fi
