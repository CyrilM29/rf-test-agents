---
name: empreintes-sur-les-octets-et-fins-de-ligne
description: >-
  2026-10-22, l'empreinte d'une preuve de sidecar se calcule sur les octets :
  un plan signé en LF puis extrait en CRLF fait déclarer le sidecar illisible ;
  chaque dépôt qui garde des sidecars fige LF dans la copie de travail
type: projet
date: 2026-10-22
---

`agent_contract.py handoff` recalcule l'empreinte de chaque preuve sur les
octets du fichier tel qu'il est sur le disque. Sur un poste Windows réglé en
`core.autocrlf=true`, un dépôt sans `.gitattributes` extrait ses fichiers en
CRLF : un plan signé en LF ne correspond alors plus à son sidecar, et le
script répond seulement `Invalid or unreadable agent artifact.`.

Vu deux fois dans la famille : ODOOFX d'abord, qui a figé ses plans en LF, puis
RF_GenAI le 2026-10-22, sur deux sidecars sains. Le diagnostic qui tranche :
recalculer l'empreinte sur la copie de travail, sur la même copie ramenée en
LF et sur la version de `HEAD`. Si seule la version LF correspond, ce sont les
fins de ligne ; si aucune ne correspond, le plan a réellement changé et le
sidecar doit être re-signé par le planner.

Décision de méthode : le contrat (§ Handoff) le dit désormais, et chaque dépôt
de la famille porte un `.gitattributes` `* text=auto eol=lf`, binaires exclus.

Piège de la remise en LF : un fichier `skip-worktree` (adaptation locale du
poste, par exemple une déclaration MCP) n'apparaît pas dans `git status` et
refuse `git checkout -- <fichier>`. Le convertir sur place, ou l'exclure, mais
ne jamais le supprimer pour le ré-extraire. Après une conversion sur place,
`git status` peut garder des fichiers « modifiés » sans aucune différence :
`git add` de ces seuls fichiers les rend identiques à `HEAD`.
