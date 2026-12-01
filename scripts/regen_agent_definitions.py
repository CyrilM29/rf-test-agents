"""Décline les définitions d'agents (source canonique :
``.claude/agents/rf-*.md``, format subagent Claude Code) en chat modes GitHub
Copilot pour VS Code (``.github/chatmodes/<name>.chatmode.md``).

Porté depuis le projet SAPFX (même auteur), où le mécanisme est né. Le
principe : une source unique, des cibles GÉNÉRÉES (jamais éditées à la main),
et un mode ``--check`` qui vérifie que les cibles committées correspondent
encore à la source. C'est la réponse mécanique à la convention #7 de ce dépôt
(« les définitions de `.claude/agents/` sont la source canonique ; si d'autres
formats d'assistants en sont dérivés, les GÉNÉRER, jamais les forker »).

Le corps (les instructions de l'agent) est copié tel quel : seul le
frontmatter change de dialecte :

- Claude Code : ``name``/``description``/``tools``, outils MCP nommés
  ``mcp__<serveur>__<outil>`` ;
- VS Code / Copilot : ``description``/``tools`` en formes **qualifiées**,
  ``jeu/outil`` pour les builtins (``search/readFile``, ``edit/editFiles``…)
  et ``<serveur-mcp>/<outil>`` pour les outils MCP : le dialecte qu'émet le
  générateur de référence de Playwright
  (``packages/playwright/src/agents/generateAgents.ts``), granularité
  par outil préservée.

Chaque définition porte aussi un ``version: X.Y.Z`` (règle du 2026-09-29) :
la version de release du dépôt qui la livre, la MÊME pour tous ses agents.
Le générateur l'exige, refuse deux agents d'un même dépôt en désaccord, et
l'inscrit dans la bannière des cibles : après un changement de version, un
``--check`` signale donc toute cible non régénérée. La source de ce numéro
est propre à chaque dépôt (ici le fichier ``VERSION`` ; dans une verticale
qui publie une bibliothèque, son ``pyproject.toml``) et un test l'y épingle.

Usage ::

    python scripts/regen_agent_definitions.py           # (ré)écrit .github/chatmodes/
    python scripts/regen_agent_definitions.py --check   # vérifie sans écrire (CI)
"""
import argparse
import json
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent

# Outils Claude Code -> outils qualifiés VS Code / Copilot (agent mode), même
# dialecte que le generateAgents.ts de Playwright (`vscodeToolMap`). Un outil
# absent de cette table fait échouer la génération (fail loud) : l'ajouter ici
# (et à VSCODE_TOOLS_ORDER) en même temps qu'on l'ajoute au frontmatter d'un
# agent. `runCommands` n'a pas de forme qualifiée de référence (Playwright
# n'émet aucun outil shell) : l'alias de jeu historique reste valide.
TOOL_MAP = {
    "Read": ["search/readFile"],
    "Glob": ["search/fileSearch"],
    "Grep": ["search/textSearch"],
    "Write": ["edit/createFile", "edit/createDirectory"],
    "Edit": ["edit/editFiles"],
    "Bash": ["runCommands"],
    "PowerShell": ["runCommands"],
}

# Ordre d'émission des builtins (calqué sur `vscodeToolsOrder` de Playwright,
# + runCommands en dernier) ; les outils MCP suivent, dans leur ordre
# d'apparition dans la source.
VSCODE_TOOLS_ORDER = [
    "edit/createFile",
    "edit/createDirectory",
    "edit/editFiles",
    "search/fileSearch",
    "search/textSearch",
    "search/listDirectory",
    "search/readFile",
    "runCommands",
]

_BANNER = (
    "<!-- FICHIER GÉNÉRÉ, ne pas éditer. Source : {source}, version {version} ;\n"
    "     régénérer : python scripts/regen_agent_definitions.py -->"
)

_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


def _read_text(path):
    """Lit un fichier texte en normalisant les fins de ligne (checkout CRLF
    possible sur les runners Windows) : la comparaison ``--check`` et le parse
    du frontmatter raisonnent toujours en ``\\n``."""
    return Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")


def parse_front_matter(text):
    """Sépare ``(méta, corps)`` d'un markdown à frontmatter YAML *plat*
    (``clé: valeur`` par ligne, le seul dialecte utilisé par nos agents)."""
    if not text.startswith("---\n"):
        raise ValueError("missing front matter (expected leading '---')")
    try:
        end = text.index("\n---\n", 4)
    except ValueError:
        raise ValueError("unterminated front matter (no closing '---')") from None
    meta = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError("front matter line without ':': %r" % line)
        meta[key.strip()] = value.strip()
    return meta, text[end + len("\n---\n"):]


def map_tools(tools_value):
    """Traduit la liste d'outils Claude Code (chaîne ``A, B, C``) en outils
    qualifiés VS Code : builtins dédupliqués puis triés selon
    ``VSCODE_TOOLS_ORDER``, suivis des outils MCP (``<serveur>/<outil>``)
    dans leur ordre d'apparition."""
    builtins = []
    mcp = []
    for tool in (item.strip() for item in tools_value.split(",")):
        if not tool:
            continue
        if tool.startswith("mcp__"):
            parts = tool.split("__")
            if len(parts) < 3 or not parts[1] or not parts[2]:
                raise ValueError("unrecognized MCP tool name: %r" % tool)
            mcp.append(parts[1] + "/" + "__".join(parts[2:]))
        elif tool in TOOL_MAP:
            builtins.extend(TOOL_MAP[tool])
        else:
            raise ValueError(
                "no VS Code mapping for tool %r -- extend TOOL_MAP in "
                "scripts/regen_agent_definitions.py" % tool)
    ordered = sorted(
        dict.fromkeys(builtins),
        key=lambda t: (VSCODE_TOOLS_ORDER.index(t)
                       if t in VSCODE_TOOLS_ORDER else len(VSCODE_TOOLS_ORDER)))
    return ordered + list(dict.fromkeys(mcp))


def render_chatmode(source_rel, meta, body):
    """Rend un chat mode VS Code depuis (méta, corps) d'une définition Claude
    Code. Les valeurs du frontmatter sont sérialisées en JSON : sous-ensemble
    de YAML : pour un échappement correct sans dépendance."""
    for required in ("description", "tools", "version"):
        if required not in meta:
            raise ValueError("front matter of %s lacks %r" % (source_rel, required))
    if not _VERSION_RE.fullmatch(meta["version"]):
        raise ValueError("front matter of %s: version %r is not X.Y.Z"
                         % (source_rel, meta["version"]))
    # La version n'entre PAS dans le frontmatter VS Code (champ non reconnu
    # par Copilot) : elle voyage dans la bannière, que --check compare.
    front = "---\ndescription: %s\ntools: %s\n---\n" % (
        json.dumps(meta["description"], ensure_ascii=False),
        json.dumps(map_tools(meta["tools"]), ensure_ascii=False))
    banner = _BANNER.format(source=source_rel, version=meta["version"])
    return front + "\n" + banner + "\n" + body


def shared_version(root):
    """La version commune des définitions du dépôt ; échoue si elles divergent.

    Un dépôt livre ses agents ensemble, sous UNE version de release : deux
    numéros différents signalent un alignement oublié à la release, pas un
    choix, d'où un refus qui les nomme au lieu d'en retenir un."""
    versions = {}
    for src in _sources(Path(root)):
        meta, _ = parse_front_matter(_read_text(src))
        versions[src.name] = meta.get("version", "<absente>")
    if len(set(versions.values())) != 1:
        raise ValueError(
            "agent definitions disagree on version (%s): align every "
            "definition on the release version"
            % ", ".join("%s=%s" % item for item in sorted(versions.items())))
    return next(iter(versions.values()))


def _sources(root):
    agents_dir = root / ".claude" / "agents"
    sources = sorted(agents_dir.glob("rf-*.md"))
    if not sources:
        raise FileNotFoundError("aucune définition d'agent rf-*.md sous %s" % agents_dir)
    return sources


def iter_renders(root):
    """Liste des couples ``(cible, contenu rendu)`` pour chaque source
    ``.claude/agents/rf-*.md``, triée (sortie déterministe)."""
    root = Path(root)
    sources = _sources(root)
    renders = []
    for src in sources:
        meta, body = parse_front_matter(_read_text(src))
        name = meta.get("name", src.stem)
        source_rel = src.relative_to(root).as_posix()
        dest = root / ".github" / "chatmodes" / (name + ".chatmode.md")
        if name.endswith("-verifier"):
            if set(meta["tools"].split(", ")) - {
                "Read", "Glob", "Grep", "mcp__qa-brain__qa_search",
                "mcp__qa-brain__qa_ask", "mcp__qa-brain__qa_status",
                "mcp__qa-brain__qa_grep", "mcp__qa-brain__qa_open",
                "mcp__memoire__rappeler", "mcp__memoire__ouvrir",
            }:
                raise ValueError("Verifier tools must remain read-only")
            dest = root / ".github" / "agents" / (name + ".agent.md")
        renders.append((dest, render_chatmode(source_rel, meta, body)))
    shared_version(root)
    return renders


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true",
        help="vérifie que les chat modes committés correspondent à la source (CI)")
    parser.add_argument("--root", default=str(_ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    renders = iter_renders(args.root)
    if args.check:
        problems = []
        for dest, content in renders:
            if not dest.is_file():
                problems.append("chat mode manquant : %s" % dest)
            elif _read_text(dest) != content:
                problems.append("chat mode obsolète : %s" % dest)
        if problems:
            print("[regen_agent_definitions] ECHEC :")
            for problem in problems:
                print("  - %s" % problem)
            print("  -> régénérer : python scripts/regen_agent_definitions.py")
            return 1
        print("[regen_agent_definitions] OK -- chat modes alignés sur .claude/agents/.")
        return 0

    for dest, content in renders:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8", newline="\n")
        print("écrit : %s" % dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
