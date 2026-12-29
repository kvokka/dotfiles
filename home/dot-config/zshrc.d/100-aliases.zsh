alias ll='ls -alF'
alias la='ls -A'
alias l='ls -CF'

alias gcane='git commit --amend --no-edit'

alias docker_clean_images='docker rmi $(docker images -a --filter=dangling=true -q)'
alias docker_clean_ps='docker rm $(docker ps --filter=status=exited --filter=status=created -q)'

kill_process(){ps -aux | grep $1 | awk '{print $2}' | xargs kill -9 }

alias tmp='mkdir -p tmp && cd tmp'

alias gsha='git rev-parse HEAD'
alias gcom='git checkout master'
alias ag='aicommit2'

alias brave_debug="open -a 'Brave Browser' --args --remote-debugging-port=9222"

alias cli_llm_proxy_models='curl -H "Authorization: Bearer ${MY_CLI_LLM_PROXY_API_KEY}" "${MY_CLI_LLM_PROXY_URL}/models" | jq'
