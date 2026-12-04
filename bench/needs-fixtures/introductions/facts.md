# tinyq 1.0, the facts

- `open(path)` opens the queue in the file at `path`, and makes the file if it does not exist. It returns a `Queue`.
- `Queue.push(item)` adds an item at the end of the queue.
- `Queue.pop()` removes the first item and returns it. It returns `None` when the queue is empty.
- `Queue.close()` writes the queue to the file. The items that were pushed after the last `close()` are lost when the process stops.
