# Argo CD Application Out of Sync

## Symptoms
The application shows `OutOfSync` in the UI or the CLI:

```bash
argocd app get app-staging
```

The diff section lists fields that differ between Git and the cluster, for example `spec.replicas: 2 -> 3`.

## Find the cause
1. Read the diff with `argocd app diff app-staging`.
2. If a manual `kubectl scale` or an autoscaler changed the value, the cluster holds the newer state. Decide whether Git or the cluster should win.
3. If a controller such as a mutating webhook sets the field, add it to `ignoreDifferences`:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      jsonPointers:
        - /spec/replicas
```

## Sync the application
```bash
argocd app sync app-staging --dry-run
argocd app sync app-staging --prune
```

Run the dry run first. `--prune` deletes resources that no longer exist in Git, so review the list before you confirm.

## Repeated drift
If the application goes out of sync again within minutes, something is writing to the resource. Check who owns the fields:

```bash
kubectl get deployment app -n staging -o yaml --show-managed-fields
```

## Sync status versus health
`OutOfSync` describes Git drift. `Degraded` describes health. An application can be synced and degraded at the same time. Fix a degraded application by reading the pod events, not by syncing again.
