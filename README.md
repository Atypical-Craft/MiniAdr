# MiniAdr

Le serveur MCP en C# écrit par Claude Code dans la vidéo
**[Créer un serveur MCP en C# avec Claude Code (pas à pas)](https://youtu.be/RV9sKrqleOo)** de la chaîne Atypical Craft.

Il sert à un agent les décisions d'architecture (ADR) d'un projet, avec trois outils en lecture seule :
`list_adrs`, `search_adrs` et `get_adr` (qui peut ne renvoyer que certaines sections d'une fiche).

## Ce qu'il y a dans le dépôt

| Chemin | Ce que c'est |
|---|---|
| `MiniAdr/CLAUDE.md` | **Le cadre**, écrit avant le prompt : cinq règles, dont la preuve que c'est fini |
| `PROMPT.md` | **Le prompt**, tapé tel quel |
| `MiniAdr/` | Le code, tel que l'agent l'a écrit pendant le tournage (5 décembre 2026), créé par `dotnet new mcpserver` |
| `.mcp.json` | Le serveur partagé avec l'équipe, à la portée du projet (`claude mcp add --scope project`) |
| `docs/adr/` | Les 52 décisions d'architecture de [Ducky](https://github.com/phmatray/Ducky), pour essayer tout de suite |
| `mesure/` | La mesure de la vidéo : le contexte consommé par les fiches chargées, par le serveur et par un simple dossier |

## L'essayer

Il faut le SDK .NET 11 et Claude Code.

```bash
git clone https://github.com/Atypical-Craft/MiniAdr
cd MiniAdr
claude
```

Claude Code lit `.mcp.json`, te demande d'approuver le serveur `decisions`, puis le lance avec
`dotnet run --project MiniAdr -- docs/adr`. Pose une question dont tu connais la réponse, par exemple :
« Quel est le plancher Roslyn de Ducky, et pourquoi ? » (réponse : l'ADR-0003, remplacée par l'ADR-0049).

Pour le brancher sur tes propres fiches, passe leur dossier à la place de `docs/adr`.

## La mesure

`mesure/mesure.py` relance les sessions de la vidéo (`claude -p`, sessions isolées) et compte les tokens de contexte
de chaque requête. Il attend une copie de Ducky dans la variable `DUCKY`. Les trois passes du 5 décembre 2026 sont
dans `mesure/mesure-dossier-*.json`. Elle mesure du contexte, ni la qualité d'une réponse ni un coût en argent.

À outils égaux, sur une question : 43 234 tokens avec les 52 fiches chargées dans le `CLAUDE.md`, de 31 258 à 42 501
avec le serveur (−2 %, −2 %, −28 %), et environ 22 340 avec un simple dossier et une ligne dans le `CLAUDE.md` (−48 %
trois fois). Pour des fiches rangées dans le projet, un dossier suffit. Un serveur MCP sert quand ce que l'agent
cherche vit **en dehors** du projet.

## Pour aller plus loin

- Le vrai serveur, avec 18 outils : [AdrMcp](https://github.com/Atypical-Consulting/AdrMcp)
- Le SDK officiel de MCP pour C# : [modelcontextprotocol/csharp-sdk](https://github.com/modelcontextprotocol/csharp-sdk)

## Licences

Le code est sous licence MIT (`LICENSE`). Les fiches de `docs/adr/` viennent de
[phmatray/Ducky](https://github.com/phmatray/Ducky), sous licence Apache 2.0.
