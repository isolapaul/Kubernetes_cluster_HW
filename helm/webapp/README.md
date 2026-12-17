# Helm chart

A chart a Python backendet, az Nginx frontendet és a terhelésgenerátort telepíti. A beállítások a `values.yaml` fájlban módosíthatók.

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace av8d4j
./deploy.sh
helm status webapp -n av8d4j
helm uninstall webapp -n av8d4j
```

A script telepíti vagy frissíti a `webapp` release-t. A ConfigMapek módosítása frissítéskor újraindítja a megfelelő Deployment Podjait. Az eltávolítás a release erőforrásait törli, a `--create-namespace` opcióval létrehozott namespace-t nem.
