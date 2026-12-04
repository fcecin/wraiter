# Values of a table

The default value of a value type must be empty. When a table starts, it checks this, and it stops with an error if the default value is not empty.

To keep a value that is equal to the default value, give its type an `is_empty()` that returns false for the default value.
