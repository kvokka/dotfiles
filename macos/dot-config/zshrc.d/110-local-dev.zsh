DC_FILE_LOCAL_DEV="$HOME/.config/docker-compose/local-dev/docker-compose.yml"

# dcenv <name> [port prefix]: the environment the dc commands of this shell act on,
# or without a name MacDevContainer again (docker-compose/local-dev/README.md,
# "Named environments"). A host exports DEV_ENV to start with another one.
dcenv() {
    if (( $# )); then export DEV_ENV=$1 DEV_PORTS=${2:-}; else unset DEV_ENV DEV_PORTS; fi
}

dc() {
    local -x DEV_ENV=${DEV_ENV:-MacDevContainer} DEV_SUFFIX=
    if [[ ! $DEV_ENV =~ '^[A-Za-z0-9]([A-Za-z0-9-]{0,40}[A-Za-z0-9])?$' ]]; then
        echo "dc: DEV_ENV '$DEV_ENV' must be a hostname: letters, digits and hyphens inside, at most 42" >&2
        return 1
    fi
    [[ $DEV_ENV == MacDevContainer ]] || DEV_SUFFIX=-${(L)DEV_ENV}
    # Docker creates no container while the file of a secret is missing.
    local variable name
    for variable name in DEV_SSH_AGENT kvokka-agent DEV_SSH_AGENT_PUB kvokka-agent.pub \
        DEV_SSH_KNOWN_HOSTS known_hosts; do
        [[ -e $HOME/.secrets/ssh/$name ]] && continue
        local -x $variable=/dev/null
        echo "dc: no ~/.secrets/ssh/$name on this host, $DEV_ENV runs without it" >&2
    done
    command docker-compose -f "$DC_FILE_LOCAL_DEV" "$@"
}

alias dcup='dc up -d'
alias dcupb='dc up -d --build'
alias dcdown='dc down'
alias dcwipe='dc down --remove-orphans --rmi all --volumes'
dcrebuild() { dcwipe && dcupb }
alias dcl='dc logs -f --tail=100'
alias dcps='dc ps --format "table {{.Name}}\t{{.State}}\t{{.Ports}}"'

# Interactive shell aliases (both variants are useful)
# dcr's throwaway container skips the console's bootstrap (entrypoint.sh)
alias dcr='dc run --rm -it -e DOTFILES_BOOTSTRAP_CONTAINER=false console zsh'

# A shell in the console. While the container still sets itself up (entrypoint.sh, a child of PID 1 until it is done),
# dce follows its log first: a second `mise bootstrap` by hand would run beside the first. Ctrl-C stops the waiting alone.
dce() {
    setopt local_options no_monitor
    local setup='pgrep -P 1 -f /entrypoint.sh >/dev/null' logs
    dc exec -T console true || return # not running, as compose says itself
    if dc exec -T console sh -c "$setup"; then
        echo "dce: the container is still being set up, the shell opens after that. Its log:" >&2
        dc logs -f --no-log-prefix --tail=100 console &
        logs=$!
        {
            dc exec -T console sh -c "while $setup; do sleep 1; done" || return
        } always {
            pkill -P $logs
            kill $logs 2>/dev/null
        }
    fi
    dc exec -T console test -f /var/lib/dotfiles-bootstrapped ||
        echo "dce: the bootstrap did not finish, see \`dcl console\`. \`dc restart console\` tries again." >&2
    dc exec -it console zsh "$@"
}
