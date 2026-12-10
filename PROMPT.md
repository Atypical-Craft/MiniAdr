# Le prompt

Tapé tel quel dans Claude Code, à la racine de `MiniAdr`, après avoir écrit le cadre (`MiniAdr/CLAUDE.md`) :

```
Écris trois outils : list_adrs, search_adrs et get_adr.
get_adr peut ne renvoyer que certaines sections d'une ADR.
Les ADR sont dans le dossier qu'on donne au serveur à son lancement.
```

Le prompt dit **quoi** construire. Le cadre dit **comment**, et surtout **quand c'est fini** : la dernière règle du
`CLAUDE.md` oblige l'agent à compiler sans avertissement, puis à appeler chaque outil une fois en lançant le serveur, et
à montrer la réponse.
