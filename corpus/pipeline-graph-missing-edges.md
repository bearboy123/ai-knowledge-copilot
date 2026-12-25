# Pipeline Graph Missing Edges

## Symptoms
The pipeline UI shows a job without its upstream dependency. The run may start too early, or the graph view lists the job as an orphan. The validator prints:

```
WARN graph.validate: job "publish-docs" has no incoming edge; expected from "build-docs"
```

## Causes
Edges come from the `needs:` list in the pipeline file. A missing edge usually means one of these:
- The key is misspelled, for example `need:` instead of `needs:`, or the list is indented under the wrong job.
- The upstream job name differs in case or has a trailing space.
- The upstream job is defined in an included file that was not expanded.

## Check the file
Run the validator and print the parsed graph:

```bash
./bin/pipeline-lint pipelines/docs.yml --print-graph
```

Compare the output with the job list. Every job except the first should have at least one incoming edge.

## Fix the entry
Correct the `needs:` list so it matches the exact job key:

```yaml
jobs:
  build-docs:
    steps: [...]
  publish-docs:
    needs: [build-docs]
```

## Clear the graph cache
The UI caches graphs for ten minutes. After a fix, clear the cache so the new edges appear:

```bash
./bin/pipeline-cache clear --pipeline docs
```

If an edge still does not appear, confirm the file was saved and that the validator reports no warnings.
