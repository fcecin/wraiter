# tinyq

tinyq is a Python queue whose items live in a single file. All of the queue stays in memory, and the file gets the queue only when `close()` is called. So a queue must fit in memory. tinyq needs Python 3.11 or later. To start, read the [tutorial](tutorial.md).
