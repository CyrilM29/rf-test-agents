"""Garde pre-execution commun Claude Code/Copilot, sans decision LLM.

Trois politiques, de la plus stricte a la plus souple :

- ``RF_AGENT_READ_ONLY=1`` (environnement de l'hote) : tout ce qui n'est pas
  une lecture est refuse ;
- ``confirm`` (defaut) : tout ce qui n'est pas une lecture demande confirmation ;
- ``autonomous`` (choix explicite du proprietaire du poste, jamais committe) :
  les familles d'outils locales connues (editions, shell ordinaire, rf-mcp,
  delegation a un sous-agent) gardent les permissions de base de l'hote, et
  seules les PHASES IMPORTANTES demandent confirmation (commit, push, tag,
  reecriture d'historique, suppression, installation, publication, outil
  inconnu).

La politique se choisit par ``RF_AGENT_POLICY`` dans l'environnement de
l'hote, a defaut par le fichier local ``.claude/agent-policy.local.json``
(``{"policy": "autonomous"}``), ignore par git. Une valeur illisible retombe
sur ``confirm`` : le repli est la confirmation, jamais l'autonomie.

Seul un humain change les regles d'approbation : toucher le fichier de
politique, les reglages des hotes ou les deux scripts qui les appliquent, ou
invoquer ``/autonomie``, demande confirmation sous TOUTE politique.

Un appel qui porte la VALEUR d'un secret de l'environnement (variable declaree
par le projet, ou dont le nom dit un secret) est refuse sous toute politique,
lecture comprise : la valeur ne part ni vers un sous-agent, ni vers rf-mcp, ni
dans un fichier ou une commande. Le garde ne retire pas l'appel deja ecrit dans
la transcription de l'hote.

Une commande shell ou une etape rf-mcp qui nomme une variable PORTEUSE de valeurs de
secrets (``FLIGHT_RECORDER_SECRETS``) ou affiche l'environnement en bloc (``printenv``,
``env``, ``set``, ``Get-ChildItem Env:``, ``HKCU\\Environment``) est refusee sous toute
politique, lecture seule comprise (decision du proprietaire, 2026-12-11).

Un appel rf-mcp qui lancerait un processus (shell, git, ``subprocess``) est
refuse sous toute politique : un agent sans shell ne s'en refait pas un par le
serveur, un processus passe par l'outil shell, ou les regles ci-dessus jouent.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping
import re
import sys
from pathlib import Path

POLICY_FILE = Path(__file__).resolve().parent.parent / ".claude" / "agent-policy.local.json"
POLICIES = frozenset({"confirm", "autonomous"})

READ_TOOLS = frozenset({
    "Read", "Glob", "Grep", "read_file", "file_search", "grep_search",
    "list_dir", "semantic_search", "get_errors", "view_image",
    "search/readFile", "search/fileSearch", "search/textSearch",
    "search/listDirectory",
})
READ_MCP = frozenset({
    "mcp__qa-brain__qa_search", "mcp__qa-brain__qa_ask",
    "mcp__qa-brain__qa_status", "qa-brain/qa_search", "qa-brain/qa_ask",
    "qa-brain/qa_status", "mcp_qa-brain_qa_search", "mcp_qa-brain_qa_ask",
    "mcp_qa-brain_qa_status",
    # qa-brain 0.2.0 (2026-10-21) : correspondance exacte et voisinage,
    # deux lectures de plus.
    "mcp__qa-brain__qa_grep", "mcp__qa-brain__qa_open", "qa-brain/qa_grep",
    "qa-brain/qa_open", "mcp_qa-brain_qa_grep", "mcp_qa-brain_qa_open",
    # Memoire en fiches (2026-12-01, decision de Cyril) : deux lectures du
    # serveur memoire, sous les noms que lui donnent les hotes.
    "mcp__memoire__rappeler", "mcp__memoire__ouvrir", "memoire/rappeler",
    "memoire/ouvrir", "mcp_memoire_rappeler", "mcp_memoire_ouvrir",
    "memoire-rappeler", "memoire-ouvrir",
    # Recherche de keywords (2026-10-22, decision de Cyril, venue de SAPFX) :
    # les agents la font avant chaque choix de keyword, et elle ne lit qu'un
    # catalogue. Une verticale ajoute les noms de son propre serveur.
    "mcp__rf-mcp__find_keywords", "mcp__rf-mcp__get_keyword_info",
    "rf-mcp/find_keywords", "rf-mcp/get_keyword_info",
    "mcp_rf-mcp_find_keywords", "mcp_rf-mcp_get_keyword_info",
})

# Politique autonome : familles d'outils locales rendues aux permissions de
# l'hote. Tout le reste (outil inconnu, publication, MCP tiers) demande encore.
SHELL_TOOLS = frozenset({"Bash", "PowerShell", "run_in_terminal", "runCommands"})
EDIT_TOOLS = frozenset({
    "Write", "Edit", "NotebookEdit", "create_file", "replace_string_in_file",
    "apply_patch", "insert_edit_into_file",
    # Noms qualifiés de Copilot (dialecte des chatmodes générés).
    "edit/createFile", "edit/createDirectory", "edit/editFiles",
})
DELEGATION_TOOLS = frozenset({"Agent", "Task", "runSubagent", "SendMessage"})
HARNESS_TOOLS = frozenset({
    "ToolSearch", "Skill", "TodoWrite", "ReadNotifications", "ListAgents",
    "Monitor", "TaskStop",
})
# Trois dialectes de nommage des outils rf-mcp : Claude Code, référence
# qualifiée de Copilot, identifiant interne de Copilot (même forme que
# `mcp_qa-brain_*` ci-dessus, et forme tronquée du nom annoncé par le serveur).
AUTONOMOUS_MCP_PREFIXES = ("mcp__rf-mcp__", "rf-mcp/", "mcp_rf-mcp_", "mcp_robot_framewo_")

# Phases importantes : une commande shell qui en porte une demande toujours
# confirmation, quelle que soit la politique. Filet par motifs, pas une preuve.
# Les options de git placees avant le verbe se repetent (`-c a=b -c c=d`, `--no-pager`) : le motif les
# accepte toutes, sinon `git --no-pager push` passait sans question (mesure du 2026-11-26 ; correctif
# ecrit d'abord dans un depot hors test, remonte ici le meme jour, puis recopie dans les verticales).
IMPORTANT_COMMAND = re.compile(
    r"""\bgit(?:\s+(?:-C\s+\S+|--[\w-]+(?:=\S+)?))*\s+(?:commit|push|tag|reset|rebase|merge|cherry-pick|revert|clean
        |am|filter-branch|filter-repo|stash\s+(?:drop|clear)|branch\s+-[dD]|restore)\b
      | \bgit(?:\s+(?:-C\s+\S+|--[\w-]+(?:=\S+)?))*\s+checkout\s+--(?:\s|$)
      | \bgh\s+(?:pr|release|repo|issue|api|workflow|run|secret)\b
      | \brm\s+-\w*[rRf]
      | \b(?:Remove-Item|rmdir|Clear-Content|Stop-Process|shutdown|Restart-Computer)\b
      | \b(?:pip|pip3|uv\s+pip|npm|pnpm|yarn)\s+(?:install|uninstall|add|remove|publish)\b
      | \bnpm\s+ci\b
      | \buv\s+(?:add|remove|lock|sync|tool\s+install)\b
      | \b(?:ssh|scp|sftp)\s+\S
      | \b(?:twine|wrangler|docker|netsh|schtasks|setx)\b
      | --force\b | --no-verify\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Regles d'approbation : ce qu'un agent ne change jamais de lui-meme, quelle
# que soit la politique (le contrat interdit de les changer pour passer un
# refus). Chemins relatifs au depot, compares en fin de chemin.
APPROVAL_FILES = (
    ".claude/agent-policy.local.json", ".claude/settings.json",
    ".claude/settings.local.json", "scripts/hook_agent_permissions.py",
    "scripts/agent_policy.py",
)
APPROVAL_COMMAND = re.compile(
    r"agent_policy\.py\s+(?:on|off)\b | agent-policy\.local\.json"
    r" | hook_agent_permissions\.py | \.claude[\\/]+settings(?:\.local)?\.json",
    re.IGNORECASE | re.VERBOSE,
)
PATCH_TARGET = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", re.MULTILINE)
# Outils a entree libre : l'hote (Copilot CLI) transmet le texte brut du patch,
# sans enveloppe d'objet. Aucun autre outil n'a de texte libre pour entree.
RAW_INPUT_TOOLS = frozenset({"apply_patch"})
# La Copilot CLI renomme aussi l'outil en traduisant l'appel au format Claude
# (mesure du 2026-10-03 : tool_name chaine, different de `apply_patch`) : le
# patch se reconnait a son enveloppe, pas au nom que l'hote lui donne.
PATCH_ENVELOPE = "*** Begin Patch"
SAFE_TOOL_NAME = re.compile(r"[\w./:-]{1,64}")

# Secrets (pratique venue d'ODOOFX-238, 2026-11-19) : une etape rf-mcp lit un
# secret par son nom, %{NOM}, dans l'environnement du serveur, et un agent ne
# recoit jamais sa valeur. Une verticale declare ici les noms de ses secrets
# (ODOOFX : ODOOFX_PASSWORD, ODOOFX_API_KEY) ; toute variable dont le nom dit un
# secret est gardee aussi. Plus courte, une valeur (un mot de passe de labo egal
# a l'identifiant) se confondrait avec le reste de l'appel.
SECRET_ENVIRONMENT_VARIABLES = ()
SECRET_NAME = re.compile(r"(?:PASSWORD|PASSWD|API_KEY|SECRET|TOKEN)S?$", re.IGNORECASE)
MIN_GUARDED_SECRET_LENGTH = 16

# Processus par rf-mcp (venu d'une verticale, 2026-11-30). Le 2026-11-27, un
# planner sans shell a lance `git show` par un `Evaluate` Python dans rf-mcp ;
# le serveur est reste bloque 1800 s, deux fois. Filet par motifs, pas une
# preuve : un fichier que rf-mcp importe (resource, variables) n'est pas lu ici.
# Noms de keywords normalises comme Robot Framework le fait (casse, espaces et
# soulignes ignores, prefixe de bibliotheque retire).
PROCESS_KEYWORDS = frozenset({"runprocess", "startprocess", "run", "runandreturnrc",
                              "runandreturnrcandoutput"})
PROCESS_LIBRARIES = frozenset({"process"})
# Sensible a la casse : « the OS. System » ou « unable to run process » d'une
# description ne sont ni `os.system` ni un keyword. Une chaine entiere egale a un
# nom de keyword de processus (argument de `Run Keyword`) se juge a part, sans
# casse, comme Robot Framework la resout.
PROCESS_CODE = re.compile(
    r"""subprocess
      | (?:\bos|['"]os['"]\s*\))\s*\.\s*(?:system|popen|exec\w*|spawn\w*|posix_spawn\w*|startfile|fork\w*)\b
      | \bpty\s*\.\s*spawn\b
      | ^\s*git(?:\.exe)?(?:\s|$) | ['"]git(?:\.exe)?['"]
    """,
    re.VERBOSE | re.MULTILINE,
)
PROCESS_KEYWORD_TEXT = re.compile(r"\b(?:Run|Start)\s+Process\b|\bRun\s+And\s+Return\s+Rc\b"
                                  r"|\b(?:run|start)_process\b|\brun_and_return_rc\w*")
KEYWORD_FIELDS = frozenset({"keyword"})
LIBRARY_FIELDS = frozenset({"library_name", "libraries"})


def process_launch(arguments: object) -> str | None:
    """Ce qui, dans un appel rf-mcp, lancerait un processus : une categorie, jamais le texte de l'appel."""
    for key, value in _fields(arguments):
        if key in KEYWORD_FIELDS and isinstance(value, str) and _robot_name(value) in PROCESS_KEYWORDS:
            return "a process keyword"
        if key in LIBRARY_FIELDS:
            names = value if isinstance(value, (list, tuple)) else [value]
            if any(isinstance(item, str) and _robot_name(item) in PROCESS_LIBRARIES for item in names):
                return "the Process library"
    for text in _strings(arguments):
        if (PROCESS_CODE.search(text) or PROCESS_KEYWORD_TEXT.search(text)
                or _robot_name(text) in PROCESS_KEYWORDS - {"run"}):
            return "a process call in the step"
    return None


def _fields(value: object):
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield key, item
            yield from _fields(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _fields(item)


def _robot_name(name: str) -> str:
    """Nom normalise comme Robot Framework le resout : prefixe de bibliotheque retire, casse, espaces, soulignes.

    Seul un prefixe sans espace est un nom de bibliotheque : « ... after it. Start process » reste une phrase.
    """
    prefix, dot, last = name.strip().rpartition(".")
    if dot and re.fullmatch(r"[\w.]+", prefix):
        name = last
    return name.replace(" ", "").replace("_", "").lower()


def guarded_secrets(environ: Mapping[str, str]) -> dict:
    """Les secrets de l'environnement assez longs pour etre distingues, par nom."""
    return {name: value for name, value in environ.items()
            if (name in SECRET_ENVIRONMENT_VARIABLES or SECRET_NAME.search(name))
            and isinstance(value, str) and len(value) >= MIN_GUARDED_SECRET_LENGTH}


def carried_secret(arguments: object, environ: Mapping[str, str]) -> str | None:
    """Le nom du secret dont l'appel porte la valeur, jamais la valeur."""
    guarded = guarded_secrets(environ)
    if not guarded:
        return None
    for text in _strings(arguments):
        for name, value in guarded.items():
            if value in text:
                return name
    return None


# Variables qui PORTENT des valeurs de secrets sans en etre une par leur nom, et
# affichages de l'environnement entier (decision du proprietaire, 2026-12-11) : la
# capture du poste liste dans FLIGHT_RECORDER_SECRETS les valeurs qu'elle masque, et un
# agent qui cherchait des NOMS de secrets l'a lue, ses valeurs sont arrivees dans la
# transcription. Horizon : le texte d'une commande shell ou d'une etape rf-mcp ; un
# programme qui imprime son propre environnement (`python -c`) n'est pas vu.
SECRET_HOLDER_VARIABLES = ("FLIGHT_RECORDER_SECRETS",)
ENVIRONMENT_DUMP = re.compile(
    r"""(?:^|[;&|(`\n]|\$\()\s*(?:printenv|env|set|export\s+-p|declare\s+-[a-z]*[px][a-z]*
        |typeset\s+-x)\s*(?=$|[;&|)>`\n])
      | \b(?:Get-ChildItem|gci|dir|ls|Get-Item|gi)\b[^;|\n]*?\benv:\\?(?=$|[|;)\s'"`]|\w*[*?\[])
      | \[(?:System\.)?Environment\]::GetEnvironmentVariables\s*\(
      | \bHK(?:CU:?|EY_CURRENT_USER)\\+Environment\b
      | \b(?:Log|Get)[\s_]*Environment[\s_]*Variables\b
    """,
    re.IGNORECASE | re.VERBOSE,
)


def environment_exposure(tool: str, arguments: object) -> str | None:
    """Ce qu'une commande shell ou une etape rf-mcp lirait de l'environnement sans le devoir : un nom, jamais une valeur."""
    if tool not in SHELL_TOOLS and not tool.startswith(AUTONOMOUS_MCP_PREFIXES):
        return None
    for text in _strings(arguments):
        for name in SECRET_HOLDER_VARIABLES:
            if name.lower() in text.lower():
                return name
        if ENVIRONMENT_DUMP.search(text):
            return "the whole environment"
    return None


def _strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def host_environment(environ: Mapping[str, str] | None = None) -> dict:
    """L'environnement de l'hote, complete par les secrets UTILISATEUR de Windows qu'il ne porte pas.

    Windows ne donne une variable utilisateur qu'aux processus lances apres
    elle : un hote demarre avant que le proprietaire la pose ne la transmet pas,
    et le garde serait inerte sans cette lecture.
    """
    environ = dict(os.environ if environ is None else environ)
    for name, value in user_secret_variables().items():
        if not environ.get(name):
            environ[name] = value
    return environ


def user_secret_variables() -> dict:
    """Les variables utilisateur de Windows (``HKCU\\Environment``) declarees ou au nom de secret."""
    if sys.platform != "win32":
        return {}
    try:
        import winreg

        found = {}
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            index = 0
            while True:
                try:
                    name, value, _kind = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                if isinstance(value, str) and (name in SECRET_ENVIRONMENT_VARIABLES or SECRET_NAME.search(name)):
                    found[name] = value
        return found
    except OSError:
        return {}


def decision(payload: object, *, read_only: bool = False, policy: str = "confirm",
             environ: Mapping[str, str] | None = None) -> dict:
    """Ne jamais emettre allow : conserver les permissions de base de l'hote."""
    if not isinstance(payload, dict):
        return response("deny", "Invalid hook input.")
    tool = payload.get("tool_name")
    arguments = payload.get("tool_input")
    if isinstance(tool, str) and isinstance(arguments, str) and (
            tool in RAW_INPUT_TOOLS or arguments.lstrip().startswith(PATCH_ENVELOPE)):
        arguments = {"input": arguments}
    if not isinstance(tool, str) or not isinstance(arguments, dict):
        # La forme recue, jamais le contenu des arguments : un hote qui ne montre
        # que stderr doit pouvoir dire ce qu'il a envoye.
        named = repr(tool) if isinstance(tool, str) and SAFE_TOOL_NAME.fullmatch(tool) else type(tool).__name__
        return response("deny", (
            f"Missing tool name or structured arguments (tool_name: {named}, "
            f"tool_input: {type(arguments).__name__}, "
            f"payload keys: {sorted(k for k in payload if isinstance(k, str))})."
        ))
    secret = carried_secret(arguments, host_environment() if environ is None else environ)
    if secret:
        return response("deny", (
            f"This call carries the value of {secret}, a secret of the environment: pass it by "
            f"name (%{{{secret}}} in an rf-mcp step, the environment of a command), never written "
            "in a prompt, a step, a command or a file."
        ))
    exposed = environment_exposure(tool, arguments)
    if exposed:
        return response("deny", (
            f"This call would read {exposed}, which holds the VALUES of the workstation's secrets: "
            "a secret is checked as set by its name, never printed; a search for a variable's own "
            "name goes through the Grep tool."
        ))
    paths = [arguments[key] for key in ("file_path", "filePath") if key in arguments]
    if any(not isinstance(path, str) for path in paths):
        return response("deny", "Invalid file path.")
    if len(paths) == 2 and paths[0] != paths[1]:
        return response("deny", "Conflicting host file paths.")
    if tool in READ_TOOLS or tool in READ_MCP:
        return {}
    process = process_launch(arguments) if tool.startswith(AUTONOMOUS_MCP_PREFIXES) else None
    if process:
        return response("deny", (
            f"This rf-mcp call would start a process ({process}): rf-mcp runs Robot Framework "
            "steps against the target, never a shell, git or subprocess. A process goes through "
            "the shell tool, where this hook's rules apply; an agent without a shell has none."
        ))
    if read_only:
        return response("deny", "Read-only policy: execution, edits and unknown tools are denied.")
    if touches_approval_rules(tool, arguments):
        return response(
            "ask",
            "Approval rules (local policy, host settings, permission hook) change only by a "
            "human: confirm this exact change yourself, never to get past a refusal.",
        )
    if policy == "autonomous" and autonomous_passes(tool, arguments):
        return {}
    return response(
        "ask",
        "Confirm this exact tool call, target and arguments. Unknown effects require review; "
        "previous approval does not authorize changed arguments or replay after an unknown outcome.",
    )


def autonomous_passes(tool: str, arguments: dict) -> bool:
    """Vrai pour un appel local courant, faux pour une phase importante."""
    if tool in SHELL_TOOLS:
        command = arguments.get("command")
        return isinstance(command, str) and not IMPORTANT_COMMAND.search(command)
    return (tool in EDIT_TOOLS or tool in DELEGATION_TOOLS or tool in HARNESS_TOOLS
            or tool.startswith(AUTONOMOUS_MCP_PREFIXES))


def touches_approval_rules(tool: str, arguments: dict) -> bool:
    """Vrai si l'appel change une regle d'approbation, dans les deux dialectes."""
    if tool in SHELL_TOOLS:
        command = arguments.get("command")
        return isinstance(command, str) and bool(APPROVAL_COMMAND.search(command))
    if tool in {"Skill", "SlashCommand"}:
        name = arguments.get("skill") or arguments.get("command") or ""
        return isinstance(name, str) and "autonomie" in name.lower()
    targets = [arguments.get(key) for key in ("file_path", "filePath", "path", "notebook_path")]
    patch = arguments.get("input")
    if isinstance(patch, str):
        targets.extend(PATCH_TARGET.findall(patch))
    for target in targets:
        if isinstance(target, str):
            normalized = "/" + target.strip().replace("\\", "/").lower()
            if normalized.endswith(tuple("/" + name for name in APPROVAL_FILES)):
                return True
    return False


def load_policy(environ: Mapping[str, str] | None = None, policy_file: Path = POLICY_FILE) -> str:
    """Politique choisie par l'hote ; tout doute retombe sur ``confirm``."""
    environ = os.environ if environ is None else environ
    value = environ.get("RF_AGENT_POLICY")
    if value is None:
        try:
            value = json.loads(policy_file.read_text(encoding="utf-8")).get("policy")
        except (OSError, ValueError, AttributeError):
            value = None
    return value if value in POLICIES else "confirm"


def response(verdict: str, reason: str) -> dict:
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": verdict,
        "permissionDecisionReason": reason,
    }}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        mode = os.environ.get("RF_AGENT_READ_ONLY", "0")
        if mode not in {"0", "1"}:
            raise ValueError("Invalid policy mode")
        result = decision(payload, read_only=mode == "1", policy=load_policy())
    except Exception:
        result = response("deny", "Permission hook failed; execution is denied.")
    print(json.dumps(result))
    output = result.get("hookSpecificOutput", {})
    if output.get("permissionDecision") != "deny":
        return 0
    # Un hote qui lance la commande par un shell ramene tout code non nul a 1 et
    # ignore le JSON de stdout : la raison du refus doit aussi etre sur stderr.
    print(output.get("permissionDecisionReason", ""), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
