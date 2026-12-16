# Guide enseignant — installer et exploiter le dashboard JuiceLab

> Topologie multi-produits (JuiceLab + PwnzzAI sur un seul dashboard) :
> voir [DASHBOARD-CENTRAL.md](DASHBOARD-CENTRAL.md).

> Localized version: [TEACHER-DASHBOARD-EN.md](./TEACHER-DASHBOARD-EN.md).

> Cible : enseignant qui veut deployer le dashboard JuiceLab sur sa machine (laptop, VM ou VPS) pour suivre une cohorte d'eleves en temps reel.

> Coté élève, voir : [STUDENT-INSTALL-FR.md](./STUDENT-INSTALL-FR.md).

---

## 1. Ce que fait le dashboard

Le dashboard JuiceLab est un service Flask (port `5000` par défaut) qui :

- reçoit les évènements POSTés par les overlays JuiceLab des élèves (challenge résolu, indices consommés, journal écrit, quiz validé, flag vérifié)
- agrège ces évènements dans une base SQLite locale (`data/dashboard.sqlite`)
- expose une matrice cohorte (qui a fait quoi) au format HTML + JSON + CSV
- gère la cohorte (création, renommage, suppression, purge orphelins)
- vérifie cryptographiquement les flags des challenges (HMAC-SHA1 sur le nom du challenge avec la clé CTF partagée Juice Shop ↔ dashboard — setup détaillé en [section 5bis](#5bis-vital--juiceshop_ctf_secret-vérification-des-flags))

Aucun élève n'accède au dashboard : tout est protégé par un cookie `teacher_token` issu de `DASHBOARD_TEACHER_TOKEN`.

L'UI s'ouvre par défaut sur un **thème clair** (lisible en salle, vidéoprojecteur). Un sélecteur **clair / sombre** est dans la topbar, juste à côté du sélecteur de langue ; le choix est mémorisé par navigateur (`localStorage`).

![Matrice de cohorte en thème sombre](img/prof-dashboard-dark.png)

### 1.1 Topologie : un dashboard central pour plusieurs produits

Le dashboard se déploie **une seule fois**. JuiceLab **et** PwnzzAI sont tous deux des **clients** qui pointent dessus via `JUICELAB_DASHBOARD_URL` ; aucun des deux n'embarque ni ne redéploie le serveur. Une instance, une base SQLite, une matrice cohorte unifiée. Détails, topologie et anti-patterns : [DASHBOARD-CENTRAL.md](./DASHBOARD-CENTRAL.md).

---

## 2. Prérequis

| Outil | Version min | Notes |
|---|---|---|
| Docker Desktop / Docker Engine | 24+ | recommandé pour la production |
| Docker Compose v2 | livré | sinon `sudo apt install docker-compose-plugin` |
| OU Python | 3.10+ | si tu lances `python3 app.py` directement (dev / debug) |
| OpenSSL | livré partout | génération de tokens |
| Réseau | élèves doivent atteindre `http://<TON_IP>:<PORT>` | LAN salle, VPN, ou VPS public |
| RAM | 100 Mo libres | dashboard seul est très léger |

---

## 3. Installation — chemin recommandé (Docker)

C'est le seul chemin maintenu. `python3 app.py` direct = dev / debug uniquement.

### 3.1 Cloner

```bash
git clone https://github.com/mo0ogly/juicelab.git
cd juicelab
```

### 3.2 Générer `docker/.env` avec des tokens forts

L'installeur étudiant marche aussi pour toi — il bootstrappe `.env` proprement :

```bash
./scripts/install-student.sh -c <NOM_DE_COHORTE>
# ex: ./scripts/install-student.sh -c ANSSI
```

Ce qu'il fait pour ton dashboard :

- copie `docker/.env.example` → `docker/.env`
- génère `TEACHER_ADMIN_TOKEN` + `DASHBOARD_TEACHER_TOKEN` via `openssl rand -hex 16` (32 chars)
- garde tout token déjà valide (idempotent)
- lance `docker compose --env-file .env up -d --build`
- attend `http://127.0.0.1:3000/` et `http://127.0.0.1:5000/api/health`
- affiche les deux tokens à la fin

> **Note : l'installeur démarre AUSSI un Juice Shop local**, parce qu'il est conçu pour un poste élève. Si tu veux uniquement le dashboard sur ta machine prof (et pas un Juice Shop concurrent), édite `docker/docker-compose.yml` et commente le service `juiceshop` AVANT de lancer le script.

### 3.3 Vérifier

```bash
curl http://127.0.0.1:5000/api/health
# attendu : {"ok": true, "ts": "..."}

grep DASHBOARD_TEACHER_TOKEN docker/.env
# colle la valeur dans http://127.0.0.1:5000/login
```

---

## 4. Installation alternative — Python direct (dev / debug uniquement)

```bash
cd dashboard
pip install -r requirements.txt   # ou: python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
export DASHBOARD_TEACHER_TOKEN="$(openssl rand -hex 16)"
export DASHBOARD_PROOF_SECRET="$(openssl rand -hex 16)"
export DASHBOARD_PORT=5050
python3 app.py
```

⚠️ **Piège classique** documenté en RETEX : si tu lances `python3 app.py` à la main, **ce process N'utilise PAS `docker/.env`**. `docker/.env` est lu uniquement par `docker compose --env-file`. Un `grep DASHBOARD_TEACHER_TOKEN docker/.env` te donnera UN token, mais le process Python tournera avec UN AUTRE (celui que tu as `export` dans le shell qui l'a lancé).

Pour vérifier ce que le process tourne réellement :

```bash
PID=$(pgrep -f "python3.*app.py")
cat /proc/$PID/environ | tr '\0' '\n' | grep DASHBOARD_TEACHER_TOKEN
```

C'est la valeur affichée par cette commande qu'il faut coller dans `/login`.

---

## 5. Variables d'environnement complètes

Toutes lues par `dashboard/app.py`. À mettre dans `docker/.env` (pour Docker) ou exporter dans le shell (pour Python direct).

| Variable | Default | Usage |
|---|---|---|
| **`DASHBOARD_TEACHER_TOKEN`** | (vide → 503) | secret de login enseignant. Min 16 chars, sinon dashboard refuse de booter |
| **`DASHBOARD_PROOF_SECRET`** | (vide ou < 16 chars → signature désactivée, **503**) | HMAC-SHA256 qui signe **les preuves de lab, les diplômes ET le téléchargement de preuve côté élève** (overlay + coach PwnzzAI). Min 16 chars. Voir l'encadré ci-dessous. |
| **`JUICESHOP_CTF_SECRET`** | (vide → flag verify désactivé, **503**) | clé CTF qui valide les flags de challenge (bouton « Vérifier le flag » du score-board, +10 pts bonus). **Doit être identique au fichier `ctf.key` du Juice Shop des élèves.** Voir l'encadré [section 5bis](#5bis-vital--juiceshop_ctf_secret-vérification-des-flags). |
| `DASHBOARD_DB` | `./data/dashboard.sqlite` | chemin du fichier SQLite |
| `DASHBOARD_PORT` | `5000` | port HTTP |
| `DASHBOARD_BIND` | `0.0.0.0` | interface d'écoute. **Production : `127.0.0.1` + reverse proxy** |
| `DASHBOARD_CORS_ORIGINS` | `http://127.0.0.1:3000,http://localhost:3000` | origines autorisées à POSTer (ajoute les ports élèves si différents) |
| `DASHBOARD_DEFAULT_COHORT` | (vide) | cohorte affichée par défaut quand `?cohort=` absent |
| `DASHBOARD_LOG_LEVEL` | `INFO` | logging Python (DEBUG/INFO/WARNING/ERROR) |
| `DASHBOARD_HTTPS` | `false` | si `true` : cookies `Secure` + header HSTS |
| `TEACHER_ADMIN_TOKEN` | — | secret admin Juice Shop (purge instances, reset accounts) |
| `JUICELAB_COHORT_ID` | — | cohorte par défaut côté Juice Shop overlay |
| `JUICELAB_DEFAULT_LANGUAGE` | `fr` | langue UI overlay |

### ⚠️ VITAL — `DASHBOARD_PROOF_SECRET` (signature des preuves et diplômes)

Le dashboard signe les preuves de lab, les diplômes et le bouton
« Télécharger la preuve » (overlay Juice Shop **et** coach PwnzzAI) avec un
HMAC-SHA256 sous cette variable.

**Symptôme si absente ou < 16 chars :** clic sur diplôme/preuve →
`503 diploma signing disabled (DASHBOARD_PROOF_SECRET missing)`, et le
bouton de preuve élève renvoie une erreur.

**Mise en place (une seule fois, sur la machine qui sert le dashboard) :**

```bash
# 1. générer un secret fort (>= 16 chars ; 64 chars hex recommandés)
openssl rand -hex 32
# 2. l'ajouter au .env Docker
echo 'DASHBOARD_PROOF_SECRET=<le_hex_genere>' >> docker/.env
# 3. rebuild (le code est bâti dans l'image, pas un simple restart)
./scripts/dashboard.sh rebuild
```

**Ne JAMAIS le changer une fois des preuves/diplômes signés.** L'ancien
secret est requis pour les vérifier (`python dashboard/verify_proof.py`).
Le changer rend invérifiables toutes les preuves déjà émises. Choisis-le
une fois, sauvegarde-le hors ligne.

> Rappel déploiement : `docker/.env` n'est lu que par
> `docker compose --env-file`. Un `python3 app.py` lancé à la main ignore ce
> fichier — le secret doit alors être `export`é dans le shell appelant.

### 5bis. ⚠️ VITAL — `JUICESHOP_CTF_SECRET` (vérification des flags)

Distinct de `DASHBOARD_PROOF_SECRET`. Cette clé sert **uniquement** à valider
les flags de challenge : quand un élève résout un challenge Juice Shop en mode
CTF, le score-board affiche un flag `HMAC-SHA1(nom_du_challenge, ctf.key)`.
L'élève le colle dans l'overlay JuiceLab, qui POST vers
`/api/verify-flag` ; le dashboard recalcule le même HMAC avec
`JUICESHOP_CTF_SECRET` et compare. Match → event `flag_verified` + 10 pts bonus.

**La clé doit être IDENTIQUE au fichier `ctf.key` baké dans l'image Juice Shop
des élèves.** Le patch JuiceLab active `ctf.showFlagsInNotifications: true` mais
n'override pas `ctf.key` : l'image utilise donc la valeur par défaut du dépôt
juice-shop au commit épinglé. Récupère-la :

```bash
# valeur par défaut au commit épinglé (lue depuis l'image élève ou GitHub)
docker run --rm --entrypoint sh juicelab:latest -c 'cat /juice-shop/ctf.key'
# ou, sans image locale :
curl -s https://raw.githubusercontent.com/juice-shop/juice-shop/3b178fd/ctf.key
```

**Symptôme si absente :** le bouton « Vérifier le flag » de l'overlay affiche
`Flag verification disabled (server secret missing)` et `/api/verify-flag`
renvoie `503 flag verification disabled (JUICESHOP_CTF_SECRET missing)`.

**Mise en place (sur la machine qui sert le dashboard) :**

```bash
# 1. ajouter la cle ctf.key au .env du dashboard
echo 'JUICESHOP_CTF_SECRET=<contenu_de_ctf.key>' >> docker/.env
# 2. rebuild (code bati dans l'image, pas un simple restart)
./scripts/dashboard.sh rebuild
```

**Vérifier que c'est branché :**

```bash
# le conteneur doit exposer la cle
docker exec juicelab-dashboard printenv JUICESHOP_CTF_SECRET
# faux flag -> 200 {"valid":false} (et NON 503 = secret bien present)
curl -s -X POST http://127.0.0.1:5050/api/verify-flag \
  -H "Content-Type: application/json" \
  -d '{"student_token":"t","cohort_id":"c","challenge_key":"scoreBoardChallenge","challenge_name":"Score Board","flag":"wrong"}'
```

> Les deux fichiers compose (`docker-compose.yml` plat ET
> `docker-compose.dashboard.yml` du mode `--server`) forwardent
> `JUICESHOP_CTF_SECRET` au conteneur. Si tu pars d'un vieux clone, vérifie que
> le bloc `environment:` du service `dashboard` contient bien la ligne.

### Générer / vérifier les secrets en une commande

`./juice.sh secrets` génère et **persiste** les secrets manquants (`DASHBOARD_TEACHER_TOKEN`, `DASHBOARD_PROOF_SECRET`) dans `docker/.env`. La commande est **idempotente** : un secret déjà valide (≥ 16 chars) n'est JAMAIS réécrit — sinon les preuves/diplômes déjà signés deviendraient invérifiables. À lancer une fois avant le premier build ; `./juice.sh build` l'appelle aussi automatiquement.

---

## 6. Piloter le dashboard — `scripts/dashboard.sh`

Le code du dashboard est **bâti dans l'image Docker** (pas monté en volume) : un changement de `.py` / `.css` / template exige un **rebuild**, pas un simple restart. Le volume SQLite survit à toutes les sous-commandes ci-dessous — aucune ne détruit les données.

### Menu interactif

Lancé **sans argument**, `scripts/dashboard.sh` affiche un menu numéroté :

```bash
./scripts/dashboard.sh
```

```
=== JuiceLab dashboard prof ===
  1) update   - git pull + rebuild (deployer une maj)
  2) rebuild  - rebuild image (sans git pull)
  3) start    - demarrer
  4) stop     - arreter
  5) restart  - redemarrer (sans rebuild)
  6) status   - etat + healthcheck
  7) logs     - suivre les logs (Ctrl-C pour sortir)
  0) quitter
```

### Sous-commandes directes (scriptables)

| Commande | Effet |
|---|---|
| `dashboard.sh update` | **`git pull origin main` PUIS rebuild** — déployer une mise à jour du code |
| `dashboard.sh rebuild` | rebuild image + recreate (sans git pull) |
| `dashboard.sh start` | démarre (sans rebuild) |
| `dashboard.sh stop` | arrête le conteneur |
| `dashboard.sh restart` | stop + start (sans rebuild) |
| `dashboard.sh status` | état + healthcheck |
| `dashboard.sh logs` | suit les logs (`Ctrl-C` pour sortir) |
| `dashboard.sh menu` | force le menu interactif |

`update` est le chemin standard pour appliquer un nouveau commit : il fait le `git pull origin main` sur la racine du repo puis enchaîne le rebuild. Si le repo est déjà à jour, il rebuild quand même pour réappliquer l'image. Chaque action qui (re)démarre le conteneur attend le `healthcheck` avant de rendre la main.

---

## 7. Persister le dashboard avec systemd (LAN / cours sur plusieurs jours)

Pour que le dashboard survive aux reboots et redémarre tout seul, crée un service systemd user :

`~/.config/systemd/user/juicelab-dashboard.service` :

```ini
[Unit]
Description=JuiceLab dashboard
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/fpizzi/juice/docker
ExecStart=/usr/bin/docker compose --env-file .env up dashboard
ExecStop=/usr/bin/docker compose --env-file .env stop dashboard
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

Activer :

```bash
systemctl --user daemon-reload
systemctl --user enable --now juicelab-dashboard.service
loginctl enable-linger $USER          # pour que le service tourne même sans session ouverte
journalctl --user -u juicelab-dashboard -f
```

Si tu fais le `python3 app.py` direct, remplace `ExecStart` par :

```ini
WorkingDirectory=/home/fpizzi/juice/dashboard
EnvironmentFile=/home/fpizzi/juice/docker/.env
ExecStart=/usr/bin/python3 app.py
```

⚠️ Sans `EnvironmentFile=`, systemd ne lira PAS `docker/.env` — le service démarrerait sans token et te donnerait un 503 sur `/login`.

---

## 8. Réseau — exposer le dashboard aux élèves

Les élèves doivent atteindre `http://<TON_IP>:<PORT>`. Trois cas :

### Cas 1 : LAN salle physique

```bash
hostname -I        # ton IP, ex: 10.200.192.6
```

Vérifie que le firewall autorise le port :

```bash
sudo ufw allow 5000/tcp                                  # Ubuntu/Debian
# ou : sudo firewall-cmd --add-port=5000/tcp --permanent && sudo firewall-cmd --reload   # Fedora/RHEL
```

Test depuis un poste élève :

```bash
curl http://10.200.192.6:5000/api/health
```

### Cas 2 : VPN (élèves à distance)

Tu publies dans le VPN, élèves doivent être dessus. Utilise l'IP VPN, pas l'IP LAN.

### Cas 3 : VPS public

Lis [`docs/VPS_HARDENING.md`](./VPS_HARDENING.md) (HSTS, reverse proxy nginx + TLS Let's Encrypt, `DASHBOARD_BIND=127.0.0.1`). N'expose JAMAIS Flask brut sur internet.

---

## 9. Vérifier que les élèves arrivent bien

Une fois ton dashboard up et le message envoyé aux élèves :

```bash
# liste les évènements ingérés (la table events)
docker exec juicelab-dashboard \
  sqlite3 /app/data/dashboard.sqlite \
  "SELECT cohort_id, COUNT(*) FROM events GROUP BY cohort_id;"

# tail logs pour voir les POST en direct
cd docker
docker compose --env-file .env logs -f dashboard
```

### 9.1 Se connecter au dashboard (prof)

1. Ouvre `http://<TON_IP>:<PORT>/login` (en local : `http://127.0.0.1:5050/login`).
2. Dans le champ « Jeton d'accès enseignant », colle le `DASHBOARD_TEACHER_TOKEN` (affiché par l'installeur, ou `grep DASHBOARD_TEACHER_TOKEN docker/.env`).
3. Le token est stocké dans un cookie `HttpOnly` ; `/logout` le supprime.

![Page de login enseignant](img/prof-login.png)

À la première connexion, le dashboard redirige vers `/admin/cohorts` pour
**choisir la cohorte** à piloter. La liste affiche, par cohorte, le nombre
d'élèves et d'évènements ingérés.

![Sélection de cohorte](img/prof-cohorts.png)

### 9.2 Routes UI

UI :
- `/admin/cohorts` — liste / crée / purge cohortes
- `/admin/students?cohort=ANSSI` — matrice avec ligne par élève
- `/dashboard?cohort=ANSSI` — vue agrégée
- `/admin/session-report?cohort=ANSSI` — rapport de fin de séance (voir 9.4)
- `/api/cohorts/ANSSI/csv` — export CSV (auth via header `X-Teacher-Token: <token>`)

La vue agrégée donne une ligne par élève, une colonne par challenge, avec les
badges `solved` / `hints N/5` / `quiz X/100` / `journal` / `flag +10`. Sélecteur
clair/sombre dans la topbar.

![Tableau de bord prof — matrice de cohorte (thème clair)](img/prof-dashboard-light.png)

![Tableau de bord prof — matrice de cohorte (thème sombre)](img/prof-dashboard-dark.png)

---

> Sur `/dashboard`, l'indicateur **Élèves** compte les élèves **avec activité**
> (au moins un event), pas les inscrits du roster : `/admin/students` donne le
> total. Si les filtres masquent tout le monde, la matrice l'indique et
> « Effacer les filtres » la rétablit.

**Vue d'ensemble dans la matrice** (`/dashboard`) :

- **Ligne « Cohorte »** sous les en-têtes : par challenge, élèves ayant résolu /
  en cours / pas commencé, indices moyens et durée moyenne. Un challenge où
  presque tout le monde reste « en cours » appelle une explication collective.
- **Pastille de temps** dans chaque case : écart entre le premier et le dernier
  event de l'élève sur ce challenge, d'après l'horloge de son poste. Ce n'est
  pas un temps d'attention.
- **Inscrits sans activité** : les élèves validés du roster apparaissent dans la
  matrice, en grisé, même sans event. L'indicateur **Élèves** affiche « N avec
  activité · M inscrits ».

### 9.3 Panneau Alertes

Sur `/dashboard`, le panneau **Alertes** liste les alertes non acquittées de la
cohorte : Bloqué, Calé, Script suspect, Inactif, Absent.

- **Une ligne par situation** : les alertes identiques (même élève, même type,
  même challenge) sont regroupées. Le compteur `×N` indique combien d'alertes
  la ligne regroupe, « depuis le … » la date de la première.
- **OK** acquitte toute la ligne en une fois (`POST /api/alerts/<id>/ack-group`).
  En cas d'échec, la ligne reste et un message s'affiche.
- **Pas de répétition** : tant qu'une alerte n'est pas acquittée, la même
  situation n'en crée pas de nouvelle. Une fois acquittée, elle peut être
  relevée à nouveau après 60 minutes si la situation dure encore.
- L'élève est affiché par son nom du roster, sinon par le début de son token.
- **Clôture automatique** : Bloqué, Calé, Inactif et Absent décrivent une
  situation. Quand elle cesse (l'élève reprend, résout, arrive), l'alerte se
  ferme seule et disparaît du panneau. « Script suspect » est un incident : seul
  le prof le ferme.
- **Séance** : un élève est « en séance » si son dernier event date de moins de
  240 minutes (`DASHBOARD_MONITOR_SESSION_MIN`, ou clé `monitor.session_min` du fichier
  `DASHBOARD_CONFIG_JSON`). Hors séance, plus d'alerte Bloqué / Calé / Inactif :
  un élève parti la semaine dernière n'est pas « inactif ».
- **Absent** : pendant qu'au moins un élève travaille (event depuis moins de
  `idle_min`), tout élève validé du roster sans event dans la séance est
  signalé Absent.
- **Lien avec la matrice** : un clic sur le nom dans une alerte fait défiler
  jusqu'à la ligne de l'élève. Les lignes en alerte portent un liseré coloré et
  remontent en tête, la plus urgente d'abord (Bloqué, Calé, Script suspect,
  Inactif, Absent).

> Bases antérieures au 16/11/2026 : le moniteur recréait la même alerte chaque
> heure. Ces doublons restent en base ; le panneau les regroupe et un clic sur
> **OK** les acquitte tous.

### 9.4 Fiche élève, rapport de séance, historique

**Séance** : le dashboard découpe le journal de la cohorte en séances. Une
séance se termine quand aucun élève de la cohorte n'a envoyé d'event pendant
plus que l'horizon de séance des alertes (240 minutes par défaut,
`DASHBOARD_MONITOR_SESSION_MIN` ou `monitor.session_min`). Deux TD à une
semaine d'écart font donc deux séances. Le découpage utilise l'horloge du
serveur.

- **Fiche élève** (`/admin/student/<token>?cohort=…`, lien « Détail » de la
  matrice) : un récit par challenge, dans l'ordre où l'élève les a ouverts —
  ouverture, indices (niveau, coût), résolution, flag, quiz, journal — avec
  l'heure et l'écart depuis l'ouverture. Le résumé donne la durée (ouverture →
  résolution, ou ouverture → dernier event si non résolu) et le nombre
  d'indices. Les challenges non résolus sont dépliés. Le journal brut des
  events reste disponible, replié, en bas de page.
- **Progression entre séances** (même page) : une ligne par séance de la
  cohorte, y compris celles manquées (« Absent ») — nouveaux challenges
  résolus, total cumulé, indices, quiz moyen, lien vers le rapport.
- **Rapport de séance** (`/admin/session-report?cohort=…&session=N`, bouton
  « Rapport de séance » du dashboard ; sans `session`, la dernière) :
  - **Qui revoir** : élèves sans aucune résolution, élèves « bloqués » (un
    challenge non résolu après `monitor.stuck_hints` indices ou plus, 5 par
    défaut, même seuil que l'alerte Calé), élèves validés absents.
  - **Qui a fini quoi** : résolus et commencés non résolus par élève.
  - **Challenges à retravailler** : marqués quand moins de la moitié des
    élèves qui les ont tentés dans la séance les ont résolus ; tri du plus
    raté au plus réussi.
  - **Débrief : à reprendre en priorité** : jusqu'à trois questions de quiz
    sous 50 % de bonnes réponses (taux le plus bas d'abord) avec la réponse
    fausse la plus choisie, et le challenge au plus fort nombre moyen
    d'indices par élève.
  - **Quiz : réponses par question** : pour chaque challenge et Q1-Q3, taux
    de bonnes réponses, répartition des choix A-D (options 1-4 du pack) et
    « autre » (sans réponse ou valeur invalide), erreur la plus fréquente.
    Seule la première soumission de chaque élève compte : le quiz affiche
    juste/faux après envoi. Le texte des options reste dans les packs privés,
    que le dashboard ne lit pas. Calcul : `dashboard/item_analysis.py`.
  - Bouton **Imprimer** (mise en page adaptée, navigation masquée).

Limites : les heures du récit viennent du poste de l'élève ; une séance
interrompue par une pause plus longue que l'horizon compte pour deux.
Sur un petit effectif, les taux du quiz sont une indication pour le débrief,
pas une mesure de difficulté des questions ni d'apprentissage.
Depuis le 2026-12-16, Q1, Q2 et Q3 sont envoyées telles quelles : index
d'option pour un choix multiple, texte pour une question ouverte (comptée
« autre » dans ce tableau). Avant, Q2 était forcée en nombre et une Q2 ouverte
aurait été notée 0 ; aucun pack n'était concerné (330 questions à choix multiple).

### 9.5 Diplômes

Bouton **Diplôme** du roster (`/admin/diploma/<token>?cohort=…`) et export
**ZIP** (`/api/diplomas.zip?cohort=…`, élèves validés ; mention
« participation » exclue sauf `include_all=1`).

- **Calcul** : chaque challenge résolu est noté comme sur sa preuve —
  `min(100, (100 − indices de CE challenge + quiz) / 2 + 10 si flag)` — et le
  diplôme fait la moyenne. Un challenge résolu sans quiz compte 0 au quiz ;
  le diplôme dit combien. Mention : progression ≥ 80 % et score final ≥ 70 →
  très bien ; ≥ 60 % et ≥ 60 → bien ; progression ≥ 40 % → réussite.
- **Émission** : le premier affichage (ou le ZIP) émet le diplôme et
  l'enregistre. Ensuite il est resservi à l'identique : même date, même
  signature. Si les résultats de l'élève ont changé, la page l'indique ;
  **Réémettre** crée un nouveau diplôme, l'ancien reste enregistré.
  Ouvrir un diplôme en cours de TD le fige : réémettre en fin de TD.
- **Parcours** : seuls les challenges du parcours comptent (progression,
  moyennes, indices). La liste vient de
  `overlay/frontend/src/assets/juicelab/selected_challenges.yml`, copiée dans
  l'image Docker ; sinon `DASHBOARD_PARCOURS_YML=<chemin>`. Sans liste, les
  diplômes répondent 503 plutôt que de deviner le total.
- **Élèves** : seuls les élèves validés ont un diplôme (409 sinon, page
  comme ZIP).
- **Médaille** : platine si tout le parcours est résolu et score final ≥ 95 ;
  sinon or (très bien), argent (bien), bronze (réussite) ; participation
  garde le sceau.
- **Habillage** : sceau couleur de la mention, phrase d'accroche par mention,
  et badges gagnés d'après les vrais résultats — Parcours complet (tout
  résolu), Sans filet (un challenge résolu sans indice), Chasseur de flags
  (un flag vérifié), Tête bien faite (quiz ≥ 90 %), Plume retex (un journal).
  Habillage de page seulement : il n'entre pas dans le bloc signé.
- **Langue** : le diplôme est rédigé et signé dans la langue de l'interface
  au moment de l'émission. Pour l'autre langue : changer de langue puis
  **Réémettre**.
- **ZIP** : un fichier par élève, `<mention>_<nom>_<début du token>.md` ;
  deux homonymes ne s'écrasent plus.
- **Vérification** : `python dashboard/verify_proof.py fichier.md` (avec
  `DASHBOARD_PROOF_SECRET`) affiche cohorte, mention, progression, score
  final et date d'émission. Format `diploma.v2` ; les diplômes `diploma.v1`
  antérieurs restent vérifiables (leur `SCORE_PCT` était la progression).

## 10. Gestion cohorte — workflow type

### Créer une cohorte

Pas besoin de la créer manuellement : la cohorte est créée auto au premier event qu'un élève POST avec `cohort_id: "ANSSI"`. Tu peux aussi la pré-créer via l'UI `/admin/cohorts` ou :

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" -H "Content-Type: application/json" \
  -d '{"cohort_id":"ANSSI","label":"M2 ANSSI 2026"}' \
  http://127.0.0.1:5000/api/cohorts
```

Format `cohort_id` accepté : `[a-zA-Z0-9_.-]{1,64}`.

### Noms des élèves (display_name)

Le roster affiche `COALESCE(display_name, student_token)` : sans nom, l'élève
apparaît avec son UUID technique. Deux façons de remplir le nom :

1. **Automatique via `-l PRENOM`** — quand l'élève lance
   `./scripts/install-student.sh -d <IP> -c <COHORTE> -l Amelie`, le prénom est
   envoyé dans le header `X-Instance-Label` à chaque event. Le dashboard
   **promeut ce label en `display_name`** au premier event ingéré (tant que le
   nom est vide). Plus jamais d'UUID si l'élève passe `-l`.
2. **Manuel** — l'écran `/admin/students?cohort=<COHORTE>` permet de poser /
   corriger un nom. **Un nom posé à la main est prioritaire** : il n'est jamais
   écrasé par un label élève ultérieur. Sur cet écran : les lignes sans nom
   sont marquées « Sans nom » et triées en fin de liste ; le champ
   « Rechercher » filtre par nom ou token ; les en-têtes Nom / Progression /
   Dernière activité trient la table ; un élève refusé ou en attente a un
   bouton **Approuver** à la place de **Diplôme**.

![Roster élèves — noms auto-remplis depuis -l PRENOM](img/prof-students.png)

> Un élève lancé **sans `-l`** n'a aucun label à promouvoir → il reste en UUID
> tant que tu ne le nommes pas à la main, ou qu'il ne relance pas avec
> `-l PRENOM`. La promotion auto agit sur les **nouveaux** events.

### Approuver / bloquer un élève (optionnel)

Par défaut, n'importe quel `student_token` envoyant un event pour une cohorte connue est accepté (statut `validated` implicite).

Tu peux activer le workflow d'approbation manuel : voir `docs/COHORT_WORKFLOW.md`.

### Purger les orphelins (élèves test)

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" \
  http://127.0.0.1:5000/api/cohorts/ANSSI/purge-orphans
```

Supprime les events de student_tokens qui n'existent pas dans la table `students` (utile après tests).

### Reset complet d'une cohorte

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" \
  http://127.0.0.1:5000/api/cohorts/ANSSI/reset
```

⚠️ **Irréversible.** Wipe events + students pour cette cohorte.

---

## 11. Sécurité — checklist avant un vrai TD

- [ ] `DASHBOARD_TEACHER_TOKEN` ≥ 32 chars, généré aléatoirement (`openssl rand -hex 16`). **JAMAIS** `change-me-please-1234567890` (placeholder de tests).
- [ ] `DASHBOARD_PROOF_SECRET` configuré (≥ 16 chars). **Requis** pour preuves de lab, diplômes et téléchargement de preuve élève — sinon `503`. Voir l'encadré section 5.
- [ ] `JUICESHOP_CTF_SECRET` matche celui du Juice Shop côté élève (si flag verify activé).
- [ ] `DASHBOARD_BIND=127.0.0.1` + reverse proxy si VPS exposé internet.
- [ ] `DASHBOARD_HTTPS=true` derrière un reverse proxy TLS.
- [ ] Firewall ouvert UNIQUEMENT pour le port que les élèves doivent atteindre.
- [ ] `.env` dans `.gitignore` (déjà fait, vérifie `git status` après modif).
- [ ] Backup régulier de `data/dashboard.sqlite` (volume Docker `juicelab_dashboard_db`) avant la fin du TD.

---

## 12. Backup / restore de la base

```bash
# backup (à chaud, SQLite supporte les lecteurs concurrents)
docker exec juicelab-dashboard \
  sqlite3 /app/data/dashboard.sqlite ".backup '/tmp/db.backup'"
docker cp juicelab-dashboard:/tmp/db.backup ./dashboard-$(date +%Y%m%d-%H%M).sqlite

# restore
docker cp ./dashboard-20260512-1430.sqlite juicelab-dashboard:/app/data/dashboard.sqlite
docker compose --env-file .env restart dashboard
```

---

## 13. Dépannage

### `/login` donne 503 "Dashboard disabled"

`DASHBOARD_TEACHER_TOKEN` non set ou < 16 chars dans l'env du process. Voir § 4 piège.

### Le token de `docker/.env` ne marche pas

Tu lances `python3 app.py` direct → ce process ignore `docker/.env`. Vérifie via `cat /proc/$PID/environ | tr '\0' '\n' | grep TOKEN`.

### Élèves voient `CORS error`

Ajoute leur origine à `DASHBOARD_CORS_ORIGINS` (séparateur virgule) dans `docker/.env` puis :

```bash
docker compose --env-file .env restart dashboard
```

### Élèves voient `403 join not approved`

Tu as activé le workflow d'approbation manuel et n'as pas validé l'élève. Soit valide via `/admin/students`, soit désactive le workflow (voir `docs/COHORT_WORKFLOW.md`).

### Conteneur dashboard crash-loop

```bash
docker compose --env-file .env logs --tail=200 dashboard
```

Cause fréquente : `DASHBOARD_TEACHER_TOKEN` < 16 chars → exit fail-fast au boot.

### Un élève Windows : `patch does not apply` pendant le build

Symptôme côté élève — le build Docker s'arrête à l'étape `git apply` avec
`error: <fichier>: patch does not apply` sur de nombreux fichiers. Cause : Git
for Windows a converti le patch en CRLF (`core.autocrlf=true`), incompatible
avec les sources LF de Juice Shop dans le conteneur. Le dépôt impose désormais
des fins de ligne LF (`.gitattributes`). Dis à l'élève de **re-cloner
proprement** (un vieux clone Windows garde le CRLF) :

```powershell
cd ..
Remove-Item -Recurse -Force juicelab
git clone https://github.com/mo0ogly/juicelab.git
cd juicelab
.\scripts\install-student.ps1 -Dashboard 187.124.39.123 -Cohort M2-IBI-CYBER-2027 -Label PRENOM
```

Si ça persiste : `git config --global core.autocrlf false` puis re-cloner.
macOS / Linux ne sont jamais concernés. Détail élève : `STUDENT-INSTALL-FR.md` § 6.

---

## 14. Pour aller plus loin

- [`docs/DASHBOARD-CENTRAL.md`](./DASHBOARD-CENTRAL.md) — un dashboard central, plusieurs produits clients (JuiceLab + PwnzzAI)
- [`docs/COHORT_WORKFLOW.md`](./COHORT_WORKFLOW.md) — workflow approbation manuelle
- [`docs/CLASSROOM-DEPLOYMENT.md`](./CLASSROOM-DEPLOYMENT.md) — déploiement multi-poste salle
- [`docs/CTF-INTEGRATION.md`](./CTF-INTEGRATION.md) — intégration CTFd (Mode C)
- [`docs/SECURITY_POSTURE.md`](./SECURITY_POSTURE.md) — modèle de menace + mitigations
- [`docs/THREAT_MODEL.md`](./THREAT_MODEL.md) — analyse formelle
- [`docs/VPS_HARDENING.md`](./VPS_HARDENING.md) si tu déploies sur internet
