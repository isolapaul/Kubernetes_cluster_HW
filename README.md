# Kubernetes házi feladat – AV8D4J

## Az alkalmazás

Az alkalmazás egy Nginx frontendből, egy Python backendből és egy Python terhelésgenerátorból áll. Az Nginx megjeleníti a weboldalt és továbbítja a kéréseket a backendnek. A terhelésgenerátor a backend Service-nek küld kéréseket. A backend és a terhelésgenerátor ugyanazt az image-et használja, a működési módot az `APP_MODE` változó adja meg.

```text
Böngésző → Nginx NodePort Service → Nginx Pod
                                      |
                                      v
Terhelésgenerátor → Python ClusterIP Service → Python backend Podok
                                                ↑
                                               HPA
```

A namespace `av8d4j`, az Nginx NodePortja `31331`, a backend Service portja `5437`.

A repozitórium mappái:

```text
python-app/          Python alkalmazás és Dockerfile
nginx/               HTML és Nginx konfiguráció
kubernetes/          önálló Kubernetes-manifesztfájlok
helm/webapp/         Helm chart és sablonok
kepek/               a tesztek képernyőképei
deploy.sh            Helm telepítőscript
README.md            leírás és eredmények
```

A backend végpontjai:

- `/api/message`: üzenet.
- `/api/info`: a backend hostname-je és verziója.
- `/api/compute`: CPU-igényes prímszámszámítás. A `seconds` paraméter legfeljebb 15 másodperc lehet.
- `/health`: állapotellenőrzés.

## Docker

A Python image-et a saját gépemen építettem meg, majd feltöltöttem Docker Hubra. A jelenlegi forráskód a `2.0` verzióhoz tartozik:

```bash
docker build -t kubernetes-av8d4j:2.0 ./python-app
docker login
docker tag kubernetes-av8d4j:2.0 isolapaul/kubernetes-av8d4j:2.0
docker push isolapaul/kubernetes-av8d4j:2.0
```

[A 2.0 image feltöltése](kepek/docker-image-2-feltoltes.png)

## Kubernetes telepítés

Létrehoztam az `av8d4j` namespace-t, majd a `kubernetes/` könyvtárban lévő manifestekkel telepítettem az alkalmazást. Például a backendet a szerverre másolt fájlokból:

```bash
kubectl create ns av8d4j
kubectl apply -f python-deployment.yaml -f python-service.yaml
kubectl get pods,services -n av8d4j -o wide
```

A backendből két Pod indult. A Service mindkettőt megtalálta, a backend végpontjai pedig HTTP 200 választ adtak. Az Nginx a `31331`-es NodePorton szolgálta ki az oldalt.

Ha a repozitórium egésze a szerveren van, a manifestek a gyökérkönyvtárból egyben is alkalmazhatók:

```bash
kubectl apply -f kubernetes/
```

[Backend Podok](kepek/backend-podok.png) | [Service végpontjai](kepek/backend-service.png) | [Backend végpontok](kepek/backend-vegpontok.png) | [Frontend](kepek/frontend-nodeport.png)

## Terhelésgenerálás

A `load-generator-config` ConfigMapben állítottam be a terhelést:

| Változó | Feladat | Kezdőérték |
|---|---|---|
| `BACKEND_URL` | Backend Service címe | `http://python-backend:5437` |
| `REQUEST_INTERVAL` | Várakozás a kéréscsoportok között | 1 másodperc |
| `COMPUTE_DURATION` | Egy számítás időtartama | 5 másodperc |
| `CONCURRENT_REQUESTS` | Egyidejű kérések száma | 3 |

A ConfigMap átírása és alkalmazása után újraindítottam a terhelésgenerátort, hogy megkapja az új környezeti változókat:

```bash
kubectl apply -f load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n av8d4j
```

A három kísérletben a következő beállításokat használtam (`REQUEST_INTERVAL / COMPUTE_DURATION / CONCURRENT_REQUESTS`):

| Terhelés | Beállítások | HPA mérés |
|---|---|---|
| Alacsony | `10 / 1 / 1` | 33%, 2 replika |
| Közepes | `3 / 2 / 2` | 137%, 5 replika |
| Magas | `1 / 10 / 10` | 340%, 5 replika |

A magas terhelésnél az öt backendből kettő futott, három kapacitáshiány miatt `Pending` volt. A HPA-értékek egy-egy mérés eredményei. A generátor naplójában két különböző backend hostname-je is látszott.

[Alacsony terhelés](kepek/alacsony-terheles-eredmeny.png) | [Közepes terhelés](kepek/kozepes-terheles.png) | [Magas terhelés](kepek/magas-terheles.png) | [Két hostname](kepek/terhelesgenerator.png)

## Erőforrások

| Komponens | CPU request | CPU limit | Memória request | Memória limit |
|---|---:|---:|---:|---:|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx | 50m | 250m | 64Mi | 128Mi |
| Terhelésgenerátor | 50m | 200m | 64Mi | 128Mi |

A request az ütemezéshez használt erőforrásigény, a limit a felső korlát. A CPU-limit felett a rendszer lassítja a konténert; a memória-limit túllépésekor leállíthatja a folyamatot (`OOMKilled`). Nagy terhelésnél a backend végzi a számításokat, ezért annak kell a legtöbb CPU-t fogyasztania.

A fogyasztást a `kubectl top pods -n av8d4j` paranccsal néztem meg.

[CPU-fogyasztás terhelés alatt](kepek/hpa-felskala.png)

## HPA

A `python-hpa` a backend CPU-használata alapján 2 és 5 között állítja a replikák számát. Az 50%-os célt a CPU-requesthez viszonyítja, ezért szükséges a CPU-request megadása. Terhelés alatt több példányt kért, a terhelés leállítása után pedig visszaállt kettőre.

```bash
kubectl get hpa -n av8d4j
kubectl describe hpa python-hpa -n av8d4j
```

![HPA felskálázás](kepek/hpa-felskala.png)

![HPA visszaskálázás](kepek/hpa-visszaskala.png)

## Hibatűrés

A Deployment kezeli a kívánt állapotot, a ReplicaSet fenntartja a megfelelő számú Podot, a Service pedig stabil címet ad a Podokhoz. Egy Pod törlésekor a kívánt replikaszám nem változik csak azért, mert a Pod eltűnt: a ReplicaSet újat hoz létre, a HPA pedig továbbra is módosíthatja a kívánt számot.

Töröltem egy backend Podot és az Nginx Podot is. Mindkettő helyett új jött létre, utána a backend és az oldal elérhető volt. Az Nginxből egy példány fut, ezért annak cseréje alatt lehet kiesés.

[Backend helyreállása](kepek/backend-helyreallas.png) | [Nginx helyreállása](kepek/nginx-helyreallas.png)

## Konfiguráció és image frissítése

Az Nginx HTML-jét ConfigMapből módosítottam, az új tartalom image újraépítése nélkül megjelent. A Python image-et `1.0`-ról `2.0`-ra frissítettem: a `Knock knock` üzenetet `Who's there?` váltotta. A rolling update sikeres volt.

[HTML frissítése](kepek/nginx-configmap-frissites.png) | [Rolling update](kepek/backend-rolling-update.png) | [A 2.0 válasza](kepek/backend-2-valasz.png)

## Helm

A chart a `helm/webapp` könyvtárban van, a beállításai a `values.yaml` fájlban módosíthatók. A chart alapértelmezett image-tagje `1.0`, a kísérletben a `2.0` verziót használtam.

A chartot ellenőriztem, majd a `deploy.sh` scripttel telepítettem és frissítettem. A már meglévő Kubernetes-erőforrásokat az első telepítéskor a `--take-ownership` kapcsolóval vette át a Helm. A frissítésnél megváltoztattam a terhelésgenerátor beállításait, és ellenőriztem, hogy a Pod megkapta őket.

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace av8d4j
./deploy.sh
helm list -n av8d4j
helm status webapp -n av8d4j
helm get values webapp -n av8d4j
helm uninstall webapp -n av8d4j
```

Az eltávolítás törölte a release erőforrásait, az `av8d4j` namespace megmaradt. Utána az alkalmazást a scripttel újratelepítettem.

[Helm telepítés](kepek/helm-telepites.png) | [Helm frissítés](kepek/helm-frissites.png) | [Frissített értékek a Podban](kepek/helm-frissites-pod.png) | [Eltávolítás](kepek/helm-eltavolitas.png) | [Újratelepítés](kepek/helm-ujratelepites.png)
