# The change

The issue: when the config file sets a key twice, `load` uses the first value. Users expect the last value, as in other config formats.

The diff:

```diff
--- a/config.py
+++ b/config.py
@@ def load(path):
-    for key, value in pairs:
-        if key not in out:
-            out[key] = value
+    for key, value in pairs:
+        out[key] = value
+        if key in seen:
+            log.warning("key %s is set twice; the last value is used", key)
+        seen.add(key)
--- a/test_config.py
+++ b/test_config.py
+def test_last_value_wins():
+    assert load(write("a=1\na=2"))["a"] == "2"
```
