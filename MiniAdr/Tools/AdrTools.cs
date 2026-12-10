using System.ComponentModel;
using System.Text;
using MiniAdr.Adr;
using ModelContextProtocol;
using ModelContextProtocol.Server;

namespace MiniAdr.Tools;

public sealed record AdrSummary(string Id, int Number, string Title, string Status, string Date);

public sealed record AdrSearchHit(string Id, int Number, string Title, string Status, int Score, IReadOnlyList<string> Excerpts);

[McpServerToolType]
public sealed class AdrTools(AdrRepository repository)
{
    [McpServerTool(Name = "list_adrs", Title = "Lister les ADR", ReadOnly = true, Idempotent = true, Destructive = false, OpenWorld = false)]
    [Description("Liste les décisions d'architecture (ADR) du dossier servi, triées par numéro, avec leur identifiant, titre, statut et date. "
        + "Point de départ pour trouver le numéro à passer à get_adr.")]
    public IReadOnlyList<AdrSummary> ListAdrs(
        [Description("Filtre facultatif sur le statut, insensible à la casse et par inclusion : « Accepted », « Proposed », « Superseded »… Vide = toutes les ADR.")]
        string? status = null)
    {
        return repository.LoadAll()
            .Where(a => string.IsNullOrWhiteSpace(status) || a.Status.Contains(status.Trim(), StringComparison.OrdinalIgnoreCase))
            .Select(a => new AdrSummary(a.Id, a.Number, a.Title, a.Status, a.Date))
            .ToList();
    }

    [McpServerTool(Name = "search_adrs", Title = "Chercher dans les ADR", ReadOnly = true, Idempotent = true, Destructive = false, OpenWorld = false)]
    [Description("Recherche plein texte dans le titre et le contenu des ADR. Tous les mots de la requête doivent apparaître dans l'ADR (insensible à la casse). "
        + "Renvoie les ADR trouvées, les plus pertinentes d'abord (un mot présent dans le titre compte davantage), avec quelques extraits des lignes concernées.")]
    public IReadOnlyList<AdrSearchHit> SearchAdrs(
        [Description("Mots à chercher, séparés par des espaces, par exemple « devtools middleware ». Les ADR sont rédigées en anglais.")]
        string query,
        [Description("Nombre maximal d'ADR renvoyées, entre 1 et 50. Par défaut 10.")]
        int maxResults = 10)
    {
        var terms = query.Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (terms.Length == 0)
        {
            throw new McpException("La requête est vide : donnez au moins un mot à chercher.");
        }

        maxResults = Math.Clamp(maxResults, 1, 50);
        var hits = new List<AdrSearchHit>();

        foreach (var adr in repository.LoadAll())
        {
            var lines = adr.Sections
                .SelectMany(s => s.Body.Split('\n').Prepend("## " + s.Heading))
                .Prepend(adr.Preamble)
                .ToList();
            var fullText = string.Join('\n', lines);

            if (!terms.All(t => fullText.Contains(t, StringComparison.OrdinalIgnoreCase)))
            {
                continue;
            }

            var score = terms.Sum(t => CountOccurrences(fullText, t) + 5 * CountOccurrences(adr.Title, t));
            var excerpts = adr.Sections
                .SelectMany(s => s.Body.Split('\n').Select(l => (s.Heading, Line: l.Trim())))
                .Where(x => x.Line.Length > 0 && terms.Any(t => x.Line.Contains(t, StringComparison.OrdinalIgnoreCase)))
                .Take(3)
                .Select(x => $"[{x.Heading}] {Shorten(x.Line, terms[0])}")
                .ToList();

            hits.Add(new AdrSearchHit(adr.Id, adr.Number, adr.Title, adr.Status, score, excerpts));
        }

        return hits
            .OrderByDescending(h => h.Score)
            .ThenBy(h => h.Number)
            .Take(maxResults)
            .ToList();
    }

    [McpServerTool(Name = "get_adr", Title = "Lire une ADR", ReadOnly = true, Idempotent = true, Destructive = false, OpenWorld = false)]
    [Description("Renvoie le texte Markdown d'une ADR à partir de son numéro. L'en-tête (titre, statut, date, liens) est toujours inclus. "
        + "On peut ne demander que certaines sections (Context, Decision, Consequences, Alternatives considered, Amendment…) pour économiser du contexte.")]
    public string GetAdr(
        [Description("Numéro de l'ADR, par exemple 5 pour ADR-0005.")]
        int number,
        [Description("Sections à renvoyer, par leur titre ## tel qu'il figure dans l'ADR (insensible à la casse ; un début de titre suffit, « Amendment » renvoie tous les amendements). "
            + "Omis ou vide = l'ADR entière.")]
        string[]? sections = null)
    {
        var adr = repository.Get(number);
        var requested = (sections ?? []).Select(s => s.Trim()).Where(s => s.Length > 0).ToList();

        var selected = adr.Sections.ToList();
        if (requested.Count > 0)
        {
            var unknown = requested
                .Where(r => !adr.Sections.Any(s => s.Heading.StartsWith(r, StringComparison.OrdinalIgnoreCase)))
                .ToList();
            if (unknown.Count > 0)
            {
                throw new McpException(
                    $"{adr.Id} n'a pas de section « {string.Join("», « ", unknown)} ». "
                    + $"Sections disponibles : {string.Join(", ", adr.Sections.Select(s => s.Heading))}.");
            }

            selected = adr.Sections
                .Where(s => requested.Any(r => s.Heading.StartsWith(r, StringComparison.OrdinalIgnoreCase)))
                .ToList();
        }

        var text = new StringBuilder(adr.Preamble);
        foreach (var section in selected)
        {
            text.Append("\n\n## ").Append(section.Heading).Append("\n\n").Append(section.Body);
        }

        return text.ToString();
    }

    private static int CountOccurrences(string text, string term)
    {
        var count = 0;
        for (var i = text.IndexOf(term, StringComparison.OrdinalIgnoreCase); i >= 0; i = text.IndexOf(term, i + term.Length, StringComparison.OrdinalIgnoreCase))
        {
            count++;
        }

        return count;
    }

    private static string Shorten(string line, string term, int max = 200)
    {
        if (line.Length <= max)
        {
            return line;
        }

        var at = line.IndexOf(term, StringComparison.OrdinalIgnoreCase);
        var start = Math.Clamp(at - max / 2, 0, line.Length - max);
        return (start > 0 ? "…" : "") + line.Substring(start, max) + (start + max < line.Length ? "…" : "");
    }
}
