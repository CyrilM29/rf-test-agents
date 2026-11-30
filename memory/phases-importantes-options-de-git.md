---
name: phases-importantes-options-de-git
description: >-
  2026-11-26, le motif des phases importantes du hook de permissions se
  contournait par des options placées avant le verbe de git
  (`git --no-pager push` passait sans question en politique autonome) ;
  corrigé ici, à la source, avec dix contre-épreuves, puis recopié dans les
  verticales
type: projet
date: 2026-11-26
---

Sous la politique `autonomous`, le hook `scripts/hook_agent_permissions.py`
laisse passer le travail courant et demande toujours confirmation pour les
phases importantes (commit, push, tag, suppression, installation,
publication). Le motif `IMPORTANT_COMMAND` n'admettait qu'UNE option `-C`
entre `git` et son verbe. Mesuré le 2026-11-26 sur ce dépôt et sur trois
verticales, qui portaient le même bloc à l'octet près : `git --no-pager push`,
`git -c a=b -c c=d commit` et `git --no-pager -c x=y tag v1` passaient sans
question.

Le correctif accepte toute suite d'options avant le verbe (`-C chemin`, une
option longue avec ou sans valeur, répétées). Dans le même lot, quatre
familles de commandes qui passaient aussi : la relance d'une CI distante
(`gh run`), `npm ci`, les installations par `uv` (`add`, `remove`, `lock`,
`sync`, `tool install`), et les sorties du poste (`ssh`, `scp`, `sftp`).

**Why:** le trou avait été vu dix jours plus tôt en adaptant le hook à un dépôt
hors test, corrigé là-bas seulement, avec la consigne de le remonter. Il ne
l'avait pas été : une correction faite dans une copie ne revient pas seule à
sa source. Il a été retrouvé en comparant les deux hooks, le jour où une
politique autonome venait d'être activée dans un dépôt neuf.

**How to apply:**

- `IMPORTANT_COMMAND` est un filet par motifs, pas une preuve : il se livre
  avec ses contre-épreuves. Dix cas ont été ajoutés à
  `tests/unit/test_agent_permissions.py`
  (`test_autonomous_policy_still_confirms_important_phases`), et deux cas
  vérifient que les mêmes options devant une lecture (`git --no-pager log`,
  `git -c ... status`) restent du travail courant.
- Une commande nouvelle qui doit demander entre dans le motif AVEC son cas de
  test, et un cas de lecture voisin qui doit continuer de passer.
- Un correctif du hook entre ici d'abord, puis se recopie dans chaque dépôt qui
  porte le hook, dans le même lot. Seules les listes d'un dépôt lui sont
  propres (serveurs de pilotage, secrets déclarés, phases importantes de son
  outillage) : le reste du fichier doit rester comparable d'un dépôt à l'autre.
- Mesurer avant de corriger : une sonde qui passe les mêmes commandes à chaque
  hook, en politique autonome, dit en une ligne par dépôt lequel a le défaut.
