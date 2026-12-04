# tinyq 1.0, the facts

- tinyq keeps all the items of a queue in memory.
- tinyq writes the queue to its file only when you call `close()`.
- `open(path)` opens the queue in the file at `path`. It returns a `Queue`.
