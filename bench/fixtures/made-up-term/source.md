# Retry of a job

A job runner runs jobs. When a job fails, the job runner keeps a shadow of the job. After 2 s, it runs the shadow one more time.

```
retry(job)
```
