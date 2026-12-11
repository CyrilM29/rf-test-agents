---
name: variable-porteuse-de-valeurs-lue-par-un-agent
description: >-
  2026-12-11, un agent qui cherchait des NOMS de secrets dans l'environnement a
  lu une variable qui porte les VALEURS de ceux du poste ; le hook ne gardait
  que les valeurs écrites dans un appel, jamais la lecture d'une variable ;
  refus d'une commande shell ou d'une étape rf-mcp qui la nomme ou qui affiche
  tout l'environnement
type: projet
date: 2026-12-11
---

La capture du poste pose une variable d'environnement qui liste les VALEURS des
secrets qu'elle doit masquer (`FLIGHT_RECORDER_SECRETS`). Le 2026-12-11, dans
une verticale, un agent qui cherchait quels secrets existent l'a lue ; ses
valeurs sont arrivées dans la transcription. Sans gravité là (cibles de labo
jetables), mais le garde ne l'aurait pas arrêté nulle part.

**Pourquoi le garde ne la voyait pas.** Le hook `scripts/hook_agent_permissions.py`
juge les VALEURS de secrets qu'un appel porte (`carried_secret`), jamais la
LECTURE d'une variable. Et le motif de nom `SECRET$` ne couvrait pas le pluriel
`SECRETS`, donc la variable n'entrait même pas dans les valeurs gardées.

**Le correctif** (décision du propriétaire, 2026-12-11, ODOOFX d'abord) : une
commande shell ou une étape rf-mcp qui nomme une variable porteuse
(`SECRET_HOLDER_VARIABLES`) ou qui affiche l'environnement en bloc
(`printenv`, `env`, `set`, `Get-ChildItem Env:`, `HKCU\Environment`, `Log
Environment Variables`) est refusée sous toute politique, lecture seule
comprise ; le motif de nom accepte le pluriel. Horizon écrit : un programme qui
imprime son propre environnement (`python -c`) n'est pas vu.

**How to apply :** un agent lit les NOMS de secrets dans les fichiers MCP du
projet ou dans le hook, et vérifie qu'un secret est posé par son nom, jamais en
l'affichant. Un nouveau nom de variable porteuse s'ajoute à
`SECRET_HOLDER_VARIABLES` ici d'abord, puis se recopie dans les verticales
(contre-épreuve : `tests/unit/test_environment_exposure_guard.py`). Voir aussi
[[phases-importantes-options-de-git]] : même leçon de propagation, un correctif
fait dans une copie revient à la source avant de repartir dans les autres.
