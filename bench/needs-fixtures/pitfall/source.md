# Tutorial: your first queue

## Make a queue

Call `open("jobs.q")` to make a queue in the file `jobs.q`. Then call `push("a")` and `push("b")`.

## Save it

Call `close()` before the program ends. The queue does not write the file by itself when the program ends, so without `close()` the items are lost. `close()` writes the queue to `jobs.q`. As said above, `close()` writes the queue to the file.

## Next steps

The [reference](reference.md) lists each call.
