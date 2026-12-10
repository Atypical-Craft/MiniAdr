# MiniAdr

Serveur MCP en C# (.NET 11, ModelContextProtocol 2.4), transport stdio.
Il sert les décisions d'architecture (ADR) du dossier passé en argument.
Pour les essais : les ADR sont dans ../docs/adr.

## Règles

- La sortie standard est réservée au protocole : tous les logs vont sur la sortie d'erreur.
- Chaque outil a une [Description] claire, en français, sur la méthode et sur chaque paramètre.
- Les outils qui ne modifient rien sont marqués ReadOnly.
- Une ADR introuvable lève une McpException au message lisible.
- Fini = dotnet build sans avertissement, puis chaque outil appelé une fois en lançant le serveur, réponse montrée.

