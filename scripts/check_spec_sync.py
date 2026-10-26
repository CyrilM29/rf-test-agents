"""Garde de synchronisation specs/ ↔ tests/robot/ : le plan est la source de vérité.

Le plan métier Markdown (``specs/``, écrit/relu par le métier) est l'artefact
canonique ; la suite ``.robot`` n'en est qu'une **dérivation** produite par
rf-generator. Pour que cette promesse tienne, il faut détecter la dérive dans
les deux sens :

* une suite générée porte un **marqueur de provenance** dans sa
  ``Documentation`` : ``Spec: specs/<plan>.md (sha256:<12 hex du contenu>,
  <date de génération>)`` : la date est informative, seul le hash fait foi ;
* si le plan a changé depuis la génération (hash différent), la suite est
  **périmée** → exit 1 : il faut repasser par ``/rf-generate`` (ou assumer le
  changement en re-stampant), jamais éditer la suite à la main en silence ;
* un marqueur pointant vers un plan disparu est cassé → exit 1 ;
* une suite porte UN marqueur, qui cite un plan ``specs/*.md`` : un second
  marqueur, ou un marqueur qui cite autre chose (une suite, par un
  ``--stamp`` aux arguments inversés), → exit 1 ; ``--stamp`` refuse de
  même un SPEC hors de ``specs/`` et une suite au marqueur douteux ;
* un plan portant le marqueur ``> **Statut : PÉRIMÉE (…)**`` (posé par
  rf-planner, sur proposition de rf-healer, après un vrai changement fonctionnel) → exit 1 tant que
  rf-planner n'a pas ré-exploré le flux et retiré le marqueur ;
* les plans sans suite sont listés à titre informatif (le generator n'est
  peut-être pas encore passé), jamais bloquant.

Garde de cohérence, pas générateur : la génération reste le travail de
rf-generator, qui exécute chaque étape live avant d'écrire. Seul ``--stamp``
écrit : il appose/rafraîchit le marqueur d'une suite APRÈS une (re)génération
assumée.

Adapté du garde homonyme du projet SAPFX (même auteur, Apache-2.0) ; la seule
différence : les suites sont cherchées récursivement (layout ventilé
``tests/robot/{api, ui/web, ui/mobile, cross}``).

Usage::

    python scripts/check_spec_sync.py                # le garde (CI-compatible)
    python scripts/check_spec_sync.py --stamp tests/robot/ui/web/x.robot specs/x.md
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import re
import sys
from pathlib import Path

# La date de génération est optionnelle : les suites stampées avant son
# introduction restent valides.
MARKER = re.compile(
    r"Spec:\s*(?P<spec>specs/[^\s]+\.md)\s*"
    r"\(sha256:(?P<digest>[0-9a-f]{12})(?:,\s*(?P<date>\d{4}-\d{2}-\d{2}))?\)")

# Marqueur posé par rf-planner (sur proposition de rf-healer) en tête de spec après un vrai changement
# fonctionnel ; retiré par rf-planner à la ré-exploration.
STALE = re.compile(r"^>\s*\*\*Statut\s*:\s*PÉRIMÉE", re.MULTILINE)

# Toute mention de provenance, bien formée ou non : MARKER ne voit que celles qui citent un plan, une autre
# passerait sans bruit.
ANY_MARKER = re.compile(r"Spec:\s*(?P<target>\S+)\s*\(sha256:")
SPEC_PATH = re.compile(r"^specs/\S+\.md$")

# Plans sans suite par nature : le contrat du répertoire et les feuilles de
# route produites par le mode discovery du planner.
_UNLINKED_OK = ("README.md", "couverture-proposee.md")


def spec_digest(spec_path: Path) -> str:
    """Empreinte (12 hex) du plan, fins de ligne normalisées : stable à
    travers les checkouts CRLF/LF de git sous Windows."""
    text = spec_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def find_markers(robot_dir: Path) -> list[tuple[Path, str, str]]:
    """(suite, chemin de spec, digest annoncé) pour chaque suite marquée."""
    found = []
    for suite in sorted(robot_dir.rglob("*.robot")):
        match = MARKER.search(suite.read_text(encoding="utf-8"))
        if match:
            found.append((suite, match.group("spec"), match.group("digest")))
    return found


def marker_problems(suite: Path, text: str) -> list[str]:
    """Ce qui ne va pas dans les marqueurs d'une suite : plus d'un, ou un qui ne cite pas un plan."""
    targets = [match.group("target") for match in ANY_MARKER.finditer(text)]
    problems = []
    if len(targets) > 1:
        problems.append("%s : %d marqueurs Spec: (%s), un seul est permis"
                        % (suite.name, len(targets), ", ".join(targets)))
    problems += ["%s : marqueur Spec: qui ne cite pas un plan specs/*.md : %s" % (suite.name, target)
                 for target in targets if not SPEC_PATH.match(target)]
    return problems


def check(repo_root: Path) -> int:
    """Le garde : 0 = tout est en phase, 1 = suite périmée ou marqueur cassé."""
    robot_dir = repo_root / "tests" / "robot"
    specs_dir = repo_root / "specs"
    markers = find_markers(robot_dir) if robot_dir.exists() else []
    problems = []
    linked_specs = set()
    if robot_dir.exists():
        for suite in sorted(robot_dir.rglob("*.robot")):
            problems.extend(marker_problems(suite, suite.read_text(encoding="utf-8")))
    for suite, spec_rel, digest in markers:
        spec_path = repo_root / spec_rel
        if not spec_path.exists():
            problems.append("%s : marqueur cassé, %s n'existe plus"
                            % (suite.name, spec_rel))
            continue
        linked_specs.add(spec_path.name)
        actual = spec_digest(spec_path)
        if actual != digest:
            problems.append(
                "%s : PÉRIMÉE, %s a changé depuis la génération "
                "(sha256 %s ≠ %s) : repasser par /rf-generate, ou re-stamper "
                "si le changement n'impacte pas la suite"
                % (suite.name, spec_rel, actual, digest))
    if specs_dir.exists():
        for spec_path in sorted(specs_dir.glob("*.md")):
            if spec_path.name in _UNLINKED_OK:
                continue
            if STALE.search(spec_path.read_text(encoding="utf-8")):
                problems.append(
                    "specs/%s : marquée PÉRIMÉE par rf-planner sur proposition de rf-healer (changement "
                    "fonctionnel) : re-explorer via /rf-plan ; le planner "
                    "retire le marqueur" % spec_path.name)
    if problems:
        print("[check_spec_sync] ÉCHEC :")
        for problem in problems:
            print("  - %s" % problem)
        return 1
    unlinked = [p.name for p in sorted(specs_dir.glob("*.md"))
                if p.name not in linked_specs and p.name not in _UNLINKED_OK] \
        if specs_dir.exists() else []
    print("[check_spec_sync] OK : %d suite(s) en phase avec leur spec."
          % len(markers))
    if unlinked:
        print("  (info : specs sans suite générée : %s)" % ", ".join(unlinked))
    return 0


def stamp(repo_root: Path, suite_rel: str, spec_rel: str) -> int:
    """Appose (ou rafraîchit) le marqueur de provenance d'une suite : à appeler
    APRÈS une (re)génération assumée, jamais pour masquer une dérive."""
    suite_path = repo_root / suite_rel
    spec_path = repo_root / spec_rel
    if not SPEC_PATH.match(spec_rel.replace("\\", "/")):
        print("[check_spec_sync] refusé : %s n'est pas un plan specs/*.md (l'ordre est SUITE SPEC)" % spec_rel)
        return 1
    if not suite_path.exists() or not spec_path.exists():
        print("[check_spec_sync] introuvable : %s ou %s" % (suite_rel, spec_rel))
        return 1
    digest = spec_digest(spec_path)
    marker = "Spec: %s (sha256:%s, %s)" % (
        spec_rel.replace("\\", "/"), digest, datetime.date.today().isoformat())
    # Bytes in, bytes out: text mode would turn LF into CRLF on Windows.
    text = suite_path.read_bytes().decode("utf-8")
    doubtful = marker_problems(suite_path, text)
    if doubtful:
        print("[check_spec_sync] refusé, à corriger à la main d'abord : %s" % "; ".join(doubtful))
        return 1
    if MARKER.search(text):
        text = MARKER.sub(marker, text, count=1)
    else:
        # Ancrage : première ligne de la Documentation de la suite, le
        # marqueur devient une ligne de continuation juste en dessous.
        lines = text.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith("Documentation"):
                newline = "\r\n" if line.endswith("\r\n") else "\n"
                lines.insert(index + 1, "...                 %s%s"
                             % (marker, newline))
                break
        else:
            print("[check_spec_sync] pas de ligne Documentation dans %s : "
                  "ajouter le marqueur à la main" % suite_rel)
            return 1
        text = "".join(lines)
    suite_path.write_bytes(text.encode("utf-8"))
    print("[check_spec_sync] stampé : %s ← %s" % (suite_rel, marker))
    return 0


def main(argv: list[str] | None = None) -> int:
    # Console Windows en cp1252 : le rapport contient des caractères hors page
    # de code : UTF-8 best-effort plutôt qu'un plantage à l'affichage.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".",
                        help="racine du dépôt (défaut : répertoire courant)")
    parser.add_argument("--stamp", nargs=2, metavar=("SUITE", "SPEC"),
                        help="appose/rafraîchit le marqueur de SUITE depuis SPEC")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    if args.stamp:
        return stamp(root, args.stamp[0], args.stamp[1])
    return check(root)


if __name__ == "__main__":
    sys.exit(main())
