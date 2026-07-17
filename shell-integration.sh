# vstream shell integration

_vstream_context_run() {
    local default_target="$1"
    shift
    local root context_file exit_code

    root="$(vstream dir 2>/dev/null)" || {
        echo "Not inside a stream." >&2
        return 1
    }
    context_file="$(mktemp "${TMPDIR:-/tmp}/vstream-context.XXXXXX.json")" || return 1
    if ! vstream context >"$context_file"; then
        rm -f -- "$context_file"
        return 1
    fi

    (
        cd "$root" || exit
        eval "$(vstream context --format shell)" || exit
        export VMRUN_TARGET="${VMRUN_TARGET:-$default_target}"
        export VMRUN_CONTEXT_FILE="$context_file"
        "$@"
    )
    exit_code=$?
    rm -f -- "$context_file"
    return "$exit_code"
}

# Run a command in a disposable VM for the current stream. With no arguments,
# or with an explicit `shell`, open an interactive target shell.
vm() {
    if [[ $# -eq 0 || "$1" == "shell" ]]; then
        [[ $# -gt 0 ]] && shift
        _vstream_context_run dev vmrun shell --human "$@"
    else
        _vstream_context_run dev vmrun run --human -- "$@"
    fi
}

# Generate and run an fstests batch using the current stream's fstests source.
ff() {
    local fstests
    fstests="$(vstream source fstests 2>/dev/null)" || {
        echo "The current stream has no fstests source." >&2
        return 1
    }
    _vstream_context_run fstests vmrun-fstests --fstests "$fstests" "$@"
}
