> 🇬🇧 English version: [README.md](README.md)

# rf-test-agents

**Agents de test universels pour Robot Framework : plan → generate → heal,
pilotés sur l'application vivante via le serveur
[rf-mcp](https://github.com/manykarim/rf-mcp) (RobotMCP).**

Indépendants de la technologie : les agents fonctionnent avec toute
bibliothèque Robot Framework que rf-mcp peut charger : web (Browser/Playwright,
SeleniumLibrary), APIs HTTP (RequestsLibrary), mobile (AppiumLibrary), bases de
données… Ils transposent l'idée des Playwright Test Agents
(planner / generator / healer) à l'écosystème Robot Framework, généralisés
depuis les agents SAP du projet SAPFX (même auteur). Licence : Apache-2.0.

```mermaid
flowchart TB
    APP(["Application vivante : web · API · mobile"])
    MCP{{"rf-mcp · percevoir → agir → percevoir"}}

    subgraph CYCLE ["plan → generate → heal"]
    direction LR
        PLAN["<b>rf-planner</b><br/>/rf-plan"]
        SPEC["specs/<br/><b>plan métier</b><br/>source de vérité"]
        GEN["<b>rf-generator</b><br/>/rf-generate"]
        CODE["tests/robot/ + resources/<br/>suites · page objects"]
        HEAL["<b>rf-healer</b><br/>/rf-heal"]

        PLAN ==>|"explore<br/>et observe"| SPEC
        SPEC ==>|"chaque étape<br/>rejouée live"| GEN
        GEN ==> CODE
        CODE ==>|"suite au rouge"| HEAL
        HEAL ==>|"patch<br/>resources/"| CODE
        GEN -.->|"écarts constatés"| SPEC
        HEAL -.->|"spec périmée<br/>heal-journal"| PLAN
    end

    APP <--> MCP
    MCP -.-> CYCLE

    classDef agent fill:#4f46e5,stroke:#3730a3,color:#ffffff
    classDef artefact fill:#e0e7ff,stroke:#6366f1,color:#1e1b4b
    classDef live fill:#059669,stroke:#047857,color:#ffffff
    class PLAN,GEN,HEAL agent
    class SPEC,CODE artefact
    class APP,MCP live
    style CYCLE fill:transparent,stroke:#94a3b8,stroke-dasharray:5 5
```

Les flèches pleines sont le cycle ; les pointillés sont les boucles de
rétroaction qui gardent le plan honnête : le generator consigne les écarts
entre le plan et la réalité, le healer propose une nouvelle planification quand c'est le
flux métier lui-même qui a changé, et chaque réparation atterrit dans le
journal de guérison que le planner relit à sa passe suivante.

## Les cinq agents

La méthode actuelle est définie dans [.claude/agent-contract.md](.claude/agent-contract.md)
(v1, 2026-09-06) : autorisation explicite, passage haché, cinq verdicts du healer,
budgets procéduraux (2 candidats / 20 appels / 900 secondes), journal de reprise
prudent et preuves compactes. Aucun saut, assertion affaiblie ou changement de
baseline pour du vert. La revue indépendante n'est pas un rejeu live. Les cas
négatifs de `tests/agent_eval/` ont des tests d'oracles hors ligne, pas une mesure
du comportement des modèles.

Claude Code utilise `/rf-verify` ; Copilot sélectionne `rf-verifier` après
rechargement, via `.github/agents/rf-verifier.agent.md` généré. Les quatre anciens
chatmodes restent en place. Un seul hook PreToolUse, dans `.claude/settings.json`,
sert les deux hôtes : lecteurs soumis aux permissions de base, autres appels
sur confirmation (`RF_AGENT_READ_ONLY=1` les refuse). Redémarrer et qualifier
le chargement par une lecture anodine et une édition refusée avant usage sensible.
Sur un poste de développement, le propriétaire peut basculer une politique
locale `autonomous` par `/autonomie on|off` (Claude Code ou Copilot Chat) ou
`python scripts/agent_policy.py on|off|status` (fichier
`.claude/agent-policy.local.json`, ignoré par git) : les appels courants
gardent les permissions de base de l'hôte, et seules les phases importantes
demandent (commit, push, tag, suppression, installation, publication, outil
inconnu).
Les tests valident le script configuré, pas l'interface de l'hôte. Budgets et
journal restent procéduraux, sans exécution exactement une fois ni autorisation
serveur. Journaliser les écritures non idempotentes et réparations de fichiers ;
un agent sans shell demande un exécutant autorisé, jamais davantage d'outils.

| Agent | Commande | Ce qu'il fait |
|-------|----------|---------------|
| **rf-verifier** | `/rf-verify` | Revue indépendante de l'invariant initial, des changements et des preuves de rejeu. Lecture seule, sans édition, shell, exécution ou délégation. |
| **rf-planner** | `/rf-plan` | Explore l'application vivante via rf-mcp (percevoir → agir → percevoir, snapshots ARIA, vraies réponses API) et écrit un plan de test lisible métier dans `specs/`. Chaque fait du plan a été observé live, jamais supposé. |
| **rf-generator** | `/rf-generate` | Transforme UN plan `specs/` en suite `.robot` exécutable. Sa discipline fondatrice : **aucune étape n'atterrit dans un fichier avant d'avoir été exécutée live** via rf-mcp. Les keywords métier manquants rejoignent la couche resources (page objects), jamais le corps des tests. |
| **rf-healer** | `/rf-heal` | Répare une suite en échec en corrigeant la **couche d'automatisation** (`resources/`), jamais en affaiblissant ce que le test prouve. Dérive de localisateur, timing, dérive de données et vrai changement fonctionnel ont chacun leur traitement ; un vrai changement de flux repart chez le planner. |
| **rf-istqb** | `/rf-istqb` | Agent ISTQB **hors ligne** (aucune session rf-mcp), deux modes. **Conception** : transforme les plans du planner et les sorties d'enregistrement (exports et brouillons rf-web-recorder) en un document **plan de test + cas de test ISTQB** sous `specs/istqb/` (sections ISO 29119-3, un cas de test par scénario, bloc `replay` YAML normalisé neutre vis-à-vis du framework : lisible par un humain ET rejouable par une IA avec n'importe quel framework de test). Ce qu'aucune source n'appuie reste « à compléter ». **Revue** (`/rf-istqb revue <slug>`) : audite une suite générée face à son plan (traçabilité, conception des cas, force des assertions, maintenabilité, indépendance) et écrit un rapport daté avec un verdict sous `specs/istqb/revues/` ; systématique pour toute suite générée, après `rf-verifier`. Il ne touche jamais `tests/robot/` ni `resources/`. Mode conception porté de l'agent `sap-istqb` de SAPFX. |

`/rf-generate-all` enchaîne le generator sur tous les plans éligibles
(séquentiellement : page objects partagés et session live unique ne se
parallélisent pas).

Le cycle est fermé par des gardes mécaniques et des boucles de rétroaction
explicites :

- **Provenance** : chaque suite générée embarque le hash (+ date) de son plan
  source ; `python scripts/check_spec_sync.py` échoue dès qu'un plan change
  sans régénération : **le plan est la source de vérité**.
- **Conventions** : `python scripts/check_conventions.py` rejette
  mécaniquement les localisateurs bruts dans les corps de test et tout `Sleep`
  (gate du generator, hook post-édition dans `.claude/settings.json`, CI).
- **Boucles de rétroaction** : le healer propose au planner de marquer un plan fonctionnellement
  changé `> **Statut : PÉRIMÉE (date)**` (le garde bloque jusqu'à la
  ré-exploration par le planner) ; le generator consigne les écarts
  réalité/plan dans le plan lui-même (« Écarts constatés à la génération »)
  avant re-stamp ; chaque réparation est journalisée dans
  `docs/heal-journal.md`, la mémoire des dérives que le planner lit avant
  d'écrire ses notes de localisation.
- **Mémoire en fiches** : quand le serveur MCP optionnel `memoire` est monté
  (fiches datées : leçons, décisions, pièges et règles de travail), les agents
  appellent `rappeler` devant une erreur déjà vue ou avant une décision de
  jugement, et `ouvrir` pour lire la fiche retenue. Une fiche est une
  observation datée : l'application en direct tranche, et un serveur absent
  ne bloque jamais.
- **Mémoire QA partagée** : quand le serveur MCP optionnel `qa-brain` est
  monté (RAG sur la mémoire QA de l'équipe : keywords, specs, docs, leçons
  écrites après incident réel), les quatre agents l'interrogent
  (`qa_search`, `qa_ask`, `qa_grep`, `qa_open`, `qa_status`) avant leurs
  décisions de jugement : quelle ancre tient, dans quelle couche va un
  keyword, de quelle classe relève un échec, quel risque porte un cas de
  test. `qa_grep` (qa-brain 0.2.0, 2026-10-21) dit par un fait si un keyword
  existe et avec quelle signature, `qa_open` lit le document autour d'un
  passage cité. Cela ne remplace jamais
  l'observation : l'application live tranche, un passage retrouvé est une
  piste que l'on cite, et un serveur absent tient en une ligne de rapport
  sans rien bloquer.

## Spec-Test-Driven Development (STDD)

Le cycle ci-dessus sert un seul état d'esprit, le **Spec-Test-Driven
Development**, partagé par toutes les verticales bâties sur ces agents (SAPFX
pour SAP, ODOOFX pour Odoo) :

1. **La spec d'abord, en langage humain.** La spec est une vision
   d'ensemble, large, exprimée en langage humain sous forme d'instructions,
   structurées ou non : un objectif métier, une user story, un scénario BDD,
   un cas de test ou une suite existante. Le planner la confronte au système
   réel et en écrit la version observée dans `specs/`, jamais depuis une
   hypothèse ; c'est cette version qui fait foi, relue par un humain, avec un
   statut de cycle de vie.
2. **Le test dérive de la spec.** La suite est générée depuis le plan, chaque
   étape exécutée en direct avant d'être écrite, et scellée par le sha256 du
   plan : un plan modifié sans régénération fait échouer le garde. Personne ne
   retouche une suite générée à la main pour la rattraper ; on régénère.
3. **Le développement dérive du test.** Ce que le test exige et qu'aucun
   keyword ne sait encore faire s'ajoute dans la bonne couche (`resources/`
   ici, la bibliothèque dans une verticale), jamais en contournement inline.
   Le healer répare `resources/`, jamais le test ; un flux métier qui change
   remonte à la spec.

**Lu à l'aune de TDD.** Le STDD garde la logique de TDD et la déplace d'une
brique. TDD, c'est rouge, vert, refactor : le test d'abord, il échoue, puis le
code le fait passer. En STDD, la première brique est la spec, et une spec est
*verte par défaut, en théorie* : on l'écrit, on la croit, personne ne
l'exécute, donc rien ne peut la faire échouer. Le STDD la met à l'épreuve du
système réel : rouge là où le système la réfute, verte une fois observée, et
seulement ensuite viennent le test et le code.

Ce qui distingue le STDD : la spec s'écrit en langage humain, jamais en
code, et sous n'importe quelle forme (le BDD en est une, un fichier de test
standard en est une autre) ; la version qui fait foi est observée sur le
système vivant, pas supposée, et gardée mécaniquement ; et elle pilote aussi
le code d'automatisation, pas seulement les tests.

## Conventions non négociables (ce que les agents font respecter)

1. **Les tests ne contiennent aucun localisateur brut.** CSS/XPath/ids vivent
   dans `resources/page_objects/*.resource` (un page object par page/écran/
   domaine API) ou `variables/locators.py` ; les tests parlent métier.
2. **Jamais de `Sleep` pour attendre.** Synchronisation réelle uniquement
   (`Wait For Elements State`, `Wait Until Element Is Visible`,
   `Wait Until Keyword Succeeds`).
3. **Assertions robustes.** Ids stables, rôle ARIA + nom accessible,
   `data-testid`, codes HTTP, champs JSON, comptes, jamais un libellé localisé
   quand une ancre stable existe.
4. **Jamais de localisateur inventé.** Chaque localisateur a été observé/sondé
   live avant d'être committé.
5. **Aucun credential dans un fichier.** Variables typées `Secret:` en ligne
   de commande (RF 7.4+), masquées même au niveau TRACE.

## Arborescence

```text
.claude/agents/        rf-planner / rf-generator / rf-healer / rf-istqb (définitions canoniques)
.claude/commands/      /rf-plan  /rf-generate  /rf-generate-all  /rf-heal
.claude/settings.json  hook post-édition lançant les deux gardes
.mcp.json              déclaration du serveur rf-mcp (Claude Code, portée projet)
.vscode/mcp.json       le même serveur rf-mcp, format VS Code (GitHub Copilot)
.github/chatmodes/     les agents en chat modes VS Code / Copilot (générés, ne pas éditer)
specs/                 plans de test métier (source de vérité)
resources/             common.resource + page_objects/ : la couche que les agents écrivent et réparent
variables/             env_<env>.yaml, locators.py partagé (jamais de credentials)
tests/robot/           suites générées : api/ · ui/web/ · ui/mobile/ · cross/
tests/unit/            tests pytest des scripts de garde
scripts/               check_spec_sync.py · check_conventions.py · hook_guards.py
docs/                  heal-journal.md (mémoire des dérives) · validation-live.md (runbook)
.github/workflows/     CI : tests unitaires + les deux gardes
results/               sorties robot (gitignoré)
```

## Démarrage rapide

```bash
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt                     # décommenter d'abord la bibliothèque de votre canal
rfbrowser init                                      # seulement si robotframework-browser est activé
```

Ouvrir le dossier dans Claude Code (ou tout hôte d'agents compatible MCP) :
`.mcp.json` déclare le serveur rf-mcp. Puis :

```
/rf-plan     le parcours de connexion de https://monapp.example.com
/rf-generate specs/parcours-connexion.md
/rf-heal     tests/robot/ui/web/parcours_connexion.robot
```

Avec **GitHub Copilot dans VS Code**, rien à configurer : `.vscode/mcp.json`
déclare le même serveur rf-mcp (le démarrer depuis la vue des serveurs MCP au
premier usage), et les agents sont disponibles en chat modes. Choisir
`rf-planner`, `rf-generator`, `rf-healer` ou `rf-istqb` dans le sélecteur de
mode du chat, à la place des slash commands. Les chat modes sont générés
depuis `.claude/agents/` par `scripts/regen_agent_definitions.py` : modifier
l'agent, puis régénérer. Chaque agent porte un champ `version:`, la version de
release du dépôt (ici le fichier `VERSION`) ; le générateur refuse une version
absente ou divergente et l'inscrit dans chaque chat mode généré, donc une
release qui oublie un agent fait échouer le contrôle.

## Lien avec SAPFX

L'incarnation SAP de ces agents (keywords de perception SAP GUI, moteurs de
localisation UI5, télémétrie de healing) vit dans le projet SAPFX et y reste.
Ce projet est le **cœur universel** : uniquement les contrats génériques de
rf-mcp (`manage_session`, `execute_step`, `get_session_state`,
`get_locator_guidance`, `run_test_suite`…), sans plugin applicatif requis.

## Contribuer

Les issues et les pull requests sont les bienvenues, écrites avec ou sans
l'aide de l'IA : [AI_POLICY.md](AI_POLICY.md) (en anglais) dit ce que toute
contribution doit apporter (comprise, vérifiée par un run, les contrôles locaux
verts) et ce qu'un relecteur regarde en premier.
