#!/usr/bin/env python3
"""010 — la mesure « tout charger contre chercher », sur les 52 ADR de Ducky.

Ce qu'elle mesure : des TOKENS DE CONTEXTE envoyés au modèle, pas la qualité d'une réponse.
Quatre sessions `claude -p`, même question, même isolement :

  1. temoin  : rien (ni décisions, ni MCP)                       -> la question seule
  2. charger : un CLAUDE.md qui contient les 52 ADR, sans MCP     -> la question
  3. mcp-ok  : AdrMcp branché sur les 52 ADR, sans CLAUDE.md      -> « Réponds seulement OK. »
  4. mcp     : AdrMcp branché, sans CLAUDE.md                     -> la question, jusqu'à la réponse

Isolement : chaque session tourne dans un dossier vide créé pour elle (aucun CLAUDE.md de projet ni de
dépôt au-dessus), sans réglages utilisateur ni de projet (donc sans hooks ni plugins), sans outil intégré
(`--tools ""`), et avec pour seul serveur MCP celui de `--mcp-config` (`--strict-mcp-config`).
Le CLAUDE.md global de l'utilisateur reste chargé : il est le même dans les quatre, le témoin l'absorbe.

Contexte d'une requête = input_tokens + cache_creation_input_tokens + cache_read_input_tokens,
relevé par requête (stream-json), dédoublonné par id de message.

Usage : python3 mesure.py [fichier]  |  python3 mesure.py --dossier [fichier] (le cas « dossier + Grep »)
         (écrit mesure.json à côté de ce script, ou le fichier donné :
        une passe supplémentaire n'écrase pas celle que le script cite)
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
DUCKY = Path(os.environ.get("DUCKY", Path.home() / "Repositories/phmatray/public/Ducky"))  # phmatray/Ducky @ abeca36
ADR = DUCKY / "docs/adr"
ADRMCP = "AdrMcp@0.2.1"  # la version publiée sur nuget.org, celle que lance le plugin tagout-migrate
QUESTION = ("Quel est le plancher Roslyn de Ducky, et pourquoi ? "
            "Cite le numéro de la décision d'architecture qui le fixe.")
OK = "Réponds seulement OK."
# Le cas « dossier » : les fiches restent des fichiers du projet, le CLAUDE.md n'en dit qu'une ligne,
# et l'agent cherche avec ses propres outils (Grep, Glob, Read). Pas de serveur.
UNE_LIGNE = ("Les décisions d'architecture (ADR) sont dans docs/adr/, une par fichier. "
             "Cherche-les avec Grep et n'ouvre que celles qui servent.")
OUTILS_FICHIERS = "ToolSearch,Grep,Glob,Read"


def adr_fichiers():
    fichiers = sorted(ADR.glob("*.md"))
    if len(fichiers) != 52:
        sys.exit(f"attendu 52 ADR dans {ADR}, trouvé {len(fichiers)} : le jeu a changé, la mesure ne vaut plus")
    return fichiers


def mcp_config(dossier: Path) -> Path:
    conf = dossier / "mcp.json"
    conf.write_text(json.dumps({"mcpServers": {"adr": {
        "type": "stdio", "command": "dnx",
        "args": [ADRMCP, "--yes", "--adr-root", str(ADR), "--repo-root", str(DUCKY)],
        "env": {"DOTNET_hostBuilder__reloadConfigOnChange": "false"},
    }}}))
    return conf


def session(nom: str, prompt: str, charger: bool, mcp: bool, outils: str = "", dossier_adr: bool = False) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"mesure-010-{nom}-") as d:
        dossier = Path(d)
        if charger:
            corps = "\n\n".join(f.read_text() for f in adr_fichiers())
            (dossier / "CLAUDE.md").write_text("# Les décisions d'architecture de Ducky\n\n" + corps + "\n")
        if dossier_adr:
            shutil.copytree(ADR, dossier / "docs/adr")
            (dossier / "CLAUDE.md").write_text(UNE_LIGNE + "\n")
        cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
               # « project » et pas « » : sans lui, le CLAUDE.md du dossier n'est pas lu (essai du 29 novembre :
               # « charger » rendait le même contexte que le témoin). Le dossier n'a pas de .claude/settings.json.
               "--setting-sources", "project", "--tools", outils, "--strict-mcp-config",
               "--no-session-persistence", "--max-turns", "12"]
        autorises = (["mcp__adr"] if mcp else []) + [o for o in outils.split(",") if o and o != "ToolSearch"]
        if mcp:
            cmd += ["--mcp-config", str(mcp_config(dossier))]
        if autorises:
            cmd += ["--allowedTools", *autorises]
        sortie = subprocess.run(cmd, cwd=dossier, capture_output=True, text=True, timeout=600,
                                stdin=subprocess.DEVNULL)  # sans lui, claude -p peut attendre son entrée
    evenements = [json.loads(l) for l in sortie.stdout.splitlines() if l.startswith("{")]
    if not evenements:
        sys.exit(f"{nom} : aucune sortie de claude\n{sortie.stderr[-2000:]}")

    init = next((e for e in evenements if e.get("type") == "system" and e.get("subtype") == "init"), {})
    serveurs = init.get("mcp_servers", [])
    if mcp and not any(s.get("name") == "adr" and s.get("status") == "connected" for s in serveurs):
        sys.exit(f"{nom} : AdrMcp ne s'est pas connecté ({serveurs}) : la mesure ne vaudrait rien")
    outils_mcp = [t for t in init.get("tools", []) if t.startswith("mcp__")]
    manquants = [o for o in outils.split(",") if o and o not in init.get("tools", [])]
    if manquants:
        sys.exit(f"{nom} : l'outil {manquants} n'est pas proposé ({init.get('tools')}) : la mesure ne vaudrait rien")

    requetes, vus, appels = [], set(), []
    for e in evenements:
        if e.get("type") != "assistant":
            continue
        m = e["message"]
        for bloc in m.get("content", []):
            if bloc.get("type") == "tool_use":
                appels.append(bloc["name"])
        if m["id"] in vus:
            continue
        vus.add(m["id"])
        u = m.get("usage", {})
        requetes.append({
            "contexte": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                        + u.get("cache_read_input_tokens", 0),
            "sortie": u.get("output_tokens", 0),
        })
    resultat = next((e for e in evenements if e.get("type") == "result"), {})
    return {
        "session": nom, "prompt": prompt, "charger": charger, "mcp": mcp, "outils_integres": outils, "dossier_adr": dossier_adr,
        "modele": init.get("model"),
        "outils_mcp_annonces": len(outils_mcp),
        "requetes": requetes,
        "contexte_premiere_requete": requetes[0]["contexte"] if requetes else None,
        "contexte_total": sum(r["contexte"] for r in requetes),
        "appels_outils": appels,
        "fin": resultat.get("subtype"),
        "reponse": resultat.get("result", ""),
    }


def main_dossier(fichier: str):
    """Le cas « dossier + Grep », contre les deux autres, avec LES MÊMES OUTILS pour les quatre sessions
    (ToolSearch, Grep, Glob, Read) : la base est la même partout, les écarts sont ceux des décisions."""
    adr_fichiers()
    o = OUTILS_FICHIERS
    runs = [
        session("temoin", QUESTION, charger=False, mcp=False, outils=o),
        session("charger", QUESTION, charger=True, mcp=False, outils=o),
        session("mcp", QUESTION, charger=False, mcp=True, outils=o),
        session("dossier", QUESTION, charger=False, mcp=False, outils=o, dossier_adr=True),
    ]
    t = runs[0]["contexte_premiere_requete"]
    bilan = {r["session"]: {"poids_permanent": r["contexte_premiere_requete"] - t,
                            "question_total": r["contexte_total"], "requetes": len(r["requetes"]),
                            "appels": r["appels_outils"]} for r in runs[1:]}
    out = {"date": subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip(),
           "claude": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip(),
           "ducky": str(DUCKY), "adrmcp": ADRMCP, "outils": o, "question": QUESTION, "une_ligne": UNE_LIGNE,
           "bilan": bilan, "sessions": runs}
    (ICI / fichier).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    for r in runs:
        print(f"{r['session']:8} 1re requête {r['contexte_premiere_requete']:>7} · total {r['contexte_total']:>7} · "
              f"{len(r['requetes'])} requête(s) · outils {r['appels_outils']}")


def main():
    fichiers = adr_fichiers()
    ducky_sha = subprocess.run(["git", "-C", str(DUCKY), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    runs = [
        session("temoin", QUESTION, charger=False, mcp=False),
        session("charger", QUESTION, charger=True, mcp=False),
        session("mcp-ok", OK, charger=False, mcp=True),
        session("mcp", QUESTION, charger=False, mcp=True),
        # Avec la recherche d'outils, comme une vraie session : sans elle (`--tools ""`), Claude Code charge les
        # 18 définitions d'AdrMcp dès la première requête ; avec elle, seulement leurs noms (doc MCP de Claude Code).
        # Le témoin porte aussi ToolSearch, pour que sa propre définition ne soit pas comptée au serveur.
        session("temoin-recherche", QUESTION, charger=False, mcp=False, outils="ToolSearch"),
        session("mcp-ok-recherche", OK, charger=False, mcp=True, outils="ToolSearch"),
        session("mcp-recherche", QUESTION, charger=False, mcp=True, outils="ToolSearch"),
    ]
    t, c, k, m, t2, k2, m2 = (r["contexte_premiere_requete"] for r in runs)
    bilan = {
        "decisions_chargees": c - t,          # ce que coûtent les 52 ADR dans le contexte, à chaque requête
        "definitions_outils_mcp": k - t,      # ce que coûtent les définitions d'AdrMcp, à chaque requête (à la différence près entre les deux prompts)
        "mcp_question_total": runs[3]["contexte_total"],
        "charger_question_total": runs[1]["contexte_total"],
        "temoin_question_total": runs[0]["contexte_total"],
        "outils_mcp_avec_recherche": k2 - t2,  # le même poids permanent, quand seuls les noms sont chargés d'emblée
        "mcp_recherche_question_total": runs[6]["contexte_total"],
        "temoin_recherche_question_total": runs[4]["contexte_total"],
    }
    out = {
        "date": subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip(),
        "claude": version, "ducky": {"chemin": str(DUCKY), "sha": ducky_sha, "adr": len(fichiers),
                                     "octets": sum(f.stat().st_size for f in fichiers)},
        "adrmcp": ADRMCP, "question": QUESTION, "bilan": bilan, "sessions": runs,
    }
    (ICI / (sys.argv[1] if len(sys.argv) > 1 else "mesure.json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    for r in runs:
        print(f"{r['session']:8} 1re requête {r['contexte_premiere_requete']:>7} · total {r['contexte_total']:>7} · "
              f"{len(r['requetes'])} requête(s) · outils {r['appels_outils']}")
    print(json.dumps(bilan, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dossier":  # python3 mesure.py --dossier mesure-dossier-1.json
        main_dossier(sys.argv[2] if len(sys.argv) > 2 else "mesure-dossier.json")
    else:
        main()
