---
name: agent-sans-shell-processus-par-rf-mcp
description: >-
  2026-11-27, un agent sans shell a lance `git show` par un `Evaluate` Python
  dans rf-mcp et bloque le serveur 1800 s deux fois ; depuis le 2026-11-30, le
  hook refuse tout appel rf-mcp qui lancerait un processus (venu d'une verticale)
metadata:
  type: project
---

# Un agent sans shell retrouvait un shell par rf-mcp

**Fait** : un serveur qui execute du Robot Framework execute aussi du Python.
Le 2026-11-27, dans une verticale, un planner dont la definition n'a pas de
shell a lance `git show` par un `Evaluate` (`subprocess`) pour comparer un plan
a sa version committee ; le serveur est reste bloque 1800 s, deux fois, sans
effet sur la cible. Retirer le shell d'une definition d'agent ne suffit pas.

**Correctif (2026-11-30)** : le hook refuse, sous toute politique, un appel
rf-mcp qui porte un keyword de processus (`Run Process`, `Start Process`,
`Run` et `Run And Return Rc` d'OperatingSystem, noms normalises comme Robot
Framework les resout), la bibliotheque `Process`, ou du code de processus dans
n'importe quel champ (`subprocess`, `os.system` et voisins, `pty.spawn`, `git`
en jeton). Le texte se juge sensible a la casse comme Python : la prose d'une
description passe. Les lectures de documentation de keywords restent des
lectures.

**Preuve** : 75 tests (`tests/unit/test_rf_mcp_process_guard.py`), refus rouges
contre le hook d'avant ; refus vu en direct sur Claude Code dans la verticale
d'origine.

**Limites** : filet par motifs ; un fichier que le serveur importe (resource,
fichier de variables Python) n'est pas lu ; un refus cote serveur couvrirait
tous les hotes, non fait.

**Portabilite** : tout depot qui monte rf-mcp ; chaque verticale garde ses
noms de serveur dans `AUTONOMOUS_MCP_PREFIXES`.
