# open

`open(path, flags)` opens the queue in the file at `path`. Combine the flags with `|`. The queue keeps the flags in a field, and `reopen()` uses them again. `open()` fails with `NotFound` when the file does not exist and `CREATE` is not set.
