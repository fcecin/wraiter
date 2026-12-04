# Save the queue before the process stops

This section is about the save of the queue. `close()` writes the queue to its file. The items that you push after the last `close()` are lost when the process stops. Do these steps before the process stops:

- Push the last items.
- Call `close()`.

The program below does the two steps.

```python
q.push(last_item)
q.close()
```
