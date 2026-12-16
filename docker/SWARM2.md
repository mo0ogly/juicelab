# JuiceLab · constructeur SWARM2 pour le poste pédagogique Linux

Le runtime Docker, les conteneurs et leurs volumes restent sur le poste. Le chemin
`image-sw2` prépare une image JuiceLab sur un démon temporaire rootless dédié.
Il n’importe rien dans le moteur système. Son exécution complète reste à qualifier
avec la réserve rétablie. Ne pas lancer deux constructions en parallèle.

Depuis le dépôt, `./juice.sh image-sw2 --check` vérifie le montage, les droits,
les outils et la réserve sans créer de fichier. Le contrôle précède la création
de .run et .logs. Un échec arrête ce parcours. La commande npm `./juice.sh build`
garde son rôle distinct et ne doit pas servir de repli.

Pour la qualification par le propriétaire, estimer le maximum cumulé en octets
des couches, caches, temporaires, journaux et archive, puis choisir le délai de
disponibilité du démon à partir du démarrage mesuré. Les variables de cet exemple
sont obligatoires. Le délai ne s’applique jamais à la construction elle-même.

```bash
./juice.sh image-sw2 --check --output-bytes "${ESTIMATION_OCTETS:?}"
./juice.sh image-sw2 --build "${TAG_JUICELAB:?}" --output-bytes "${ESTIMATION_OCTETS:?}" --startup-seconds "${DEMARRAGE_SECONDES:?}"
```

Le tag doit être de la forme `juicelab:nom`. Le constructeur exige SWARM2 en ext4
accessible en écriture, UUID `569185ea-9043-4407-a987-83c4bb83ac22`, et conserve
la garde de 10 Gio sur les deux volumes. L'estimation est affectée au seul
volume qui reçoit les sorties. La garde vérifie les étapes, sans quota physique
pour une croissance imprévue durant une commande. Les répertoires privés
`tmp/jl-…` contiennent le socket, data-root, exec-root, le profil et les caches.
Les journaux, image.tar et image.sha256 vont dans `swarm-evidence/jl-…`.
Le lanceur préserve les échecs et n’effectue aucune purge. En cas de doute,
rapprocher le journal et l’image avec le propriétaire avant tout nouvel essai.

Vérifier le refus sans écriture sur réserve insuffisante ou montage incompatible.
Après admission, contrôler le démon dédié, ses enfants, les chemins réels et
l’absence d’écriture du moteur système. Relire l’archive avec `sha256sum -c
image.sha256` dans son répertoire. Vérifier séparément le contenu, le tag et
le digest avant tout usage. Une archive n’autorise ni import ni activation.

Le contrôle Bash de Claude Code cible les appels Docker de construction visibles
sur ce poste. Il renvoie le code 2 aux appels directs, buildx, bake et Compose
susceptibles de construire. Il ne couvre ni les autres terminaux, ni les appels
indirects dans un script ou via une API. Compose ne sert pas au build isolé.
Conserver les conteneurs actifs. Ne pas arrêter une construction déjà lancée.
