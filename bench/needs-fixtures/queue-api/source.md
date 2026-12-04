# Use a queue

Call `open(path)` to open the queue in the file at `path`. If the file does not exist, `open` makes it. `open` reads the whole file in one read call. If the file is larger than 4 GiB, `open` fails with `TooLarge`.

Call `push(item)` to add an item at the end of the queue. Internally, the queue keeps its items in a private list named `_items`. Call `pop()` to remove the first item. `pop()` returns `None` when the queue is empty.
