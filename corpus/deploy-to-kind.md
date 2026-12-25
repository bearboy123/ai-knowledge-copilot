# Deploy to a Local kind Cluster

## Prerequisites
- A running Docker engine, such as Docker Desktop
- `kind` 0.23 or newer, `kubectl` 1.29 or newer, and `helm` 3.14 or newer

## Create the cluster
```bash
kind create cluster --name dev --config kind/cluster.yaml
kubectl cluster-info --context kind-dev
```

The config maps host port 8080 to the ingress controller. If a cluster with the same name already exists, kind exits with an error. Delete the old cluster first, or choose a new name.

## Load the image
kind cannot see images in your local Docker cache until you load them into the cluster:

```bash
docker build -t app:local .
kind load docker-image app:local --name dev
```

## Install the chart
```bash
helm upgrade --install app ./chart --namespace app --create-namespace --set image.repository=app --set image.tag=local
kubectl -n app rollout status deployment/app --timeout=120s
```

## Common errors
- `ErrImageNeverPull` or `ImagePullBackOff`: the image was not loaded. Run `kind load docker-image` again and confirm the tag matches `image.tag`.
- `Unable to connect to the server: dial tcp 127.0.0.1:6443: connectex: connection refused`: the cluster has stopped. Run `kind get clusters` and recreate it if it is missing.
- `0/1 nodes are available: 1 node(s) had untolerated taint`: delete and recreate the cluster from the config file.

## Clean up
```bash
kind delete cluster --name dev
```

Deleting the cluster removes its nodes and workloads. The image stays in your local Docker cache.
