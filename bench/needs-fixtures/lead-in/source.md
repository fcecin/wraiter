# Open a queue

Call `open(path)` to open the queue in the file at `path`. It returns a `Queue`.

The queue follows two rules:

- tinyq keeps all the items in memory.
- tinyq writes the file only when you call `close()`.
