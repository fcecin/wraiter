# Use the last value of a key that is set twice

When the config file sets a key twice, `load` now uses the last value. Before, it used the first value, and users expected the last value, as in other config formats.

In `load`, I removed the `if key not in out` check, and I moved the assignment out of it. Then I added a set named `seen`, and I add each key to it after the assignment.

I first tried to keep the first value and only add a warning, but the issue asked for the last value.

The test `test_last_value_wins` writes a file that sets `a` twice, and checks that `load` gives the second value.
