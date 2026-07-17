# vstream

`vstream` creates named development contexts composed of Git worktrees. It
owns source selection and stream lifecycle; it does not build sources or
launch virtual machines.

```sh
vstream new sev-123 -s kernel -s fstests -b sev-123
vstream source -n sev-123 kernel
vstream context -n sev-123
vstream exec -n sev-123 -- make -C kernel
```

The versioned context document records each source path, repository, commit,
branch, and dirty state. `vstream context --format shell` exports namespaced
variables such as `VSTREAM_SOURCE_KERNEL`.

## Hooks

Executable hooks may be placed in the configured `hooks_dir` using the names
`post-create`, `post-add`, `post-fork`, and `pre-delete`. Hooks receive the JSON
context document on stdin and these environment variables:

- `VSTREAM_EVENT`
- `VSTREAM_NAME`
- `VSTREAM_DIR`
- `VSTREAM_SOURCE_<NAME>`

Hook failures are warnings and do not roll back the stream operation.

## Vmrun integration

Source `shell-integration.sh` to install the personal `vm` and `ff` helpers.
They pass stream context to vmrun while vmrun targets retain all backend and VM
configuration.

```sh
vm uname -a
vm shell
ff -g btrfs/quick
```
