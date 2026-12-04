# tinyq 1.0, the facts

- `open(path, flags)` opens the queue in the file at `path`. `flags` is a combination of `CREATE` and `TRUNCATE`.
- The queue stores `flags` in a private field. `reopen(path)` opens another file with the same `flags`.
- `open()` fails with `NotFound` when the file does not exist and `CREATE` is not set.
