# Retry of a job

A job runner runs jobs. When a job fails, the job runner waits 2 s and runs the job a second time. If the second run also fails, the job runner reports the job as failed and does not run it again.

```
retry(job)
```
