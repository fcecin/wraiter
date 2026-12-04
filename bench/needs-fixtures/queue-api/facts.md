# tinyq 1.0, the facts

- `open(path)` opens the queue in the file at `path`. It makes the file if the file does not exist. It returns a `Queue`.
- `open(path)` fails with `TooLarge` when the file is larger than 4 GiB.
- `open(path)` reads the whole file in one read call.
- `Queue.push(item)` adds an item at the end of the queue.
- `Queue.pop()` removes the first item and returns it. It returns `None` when the queue is empty.
- `Queue.close()` writes the queue to the file. The items that were pushed after the last `close()` are lost when the process stops.
- The queue keeps its items in memory, in a private list named `_items`. Only `close()` writes the file.
