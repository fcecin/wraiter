# tinyq 1.0, the facts

- tinyq is a queue for Python that keeps its items in one file.
- `open(path)` opens the queue in the file at `path`, and makes the file if it does not exist. It returns a `Queue`.
- `Queue.push(item)` adds an item at the end. `Queue.pop()` removes the first item and returns it.
- `Queue.close()` writes the queue to the file. The items that were pushed after the last `close()` are lost when the process stops.
- tinyq keeps all the items in memory, so a queue must fit in memory.
- tinyq needs Python 3.11 or later.
