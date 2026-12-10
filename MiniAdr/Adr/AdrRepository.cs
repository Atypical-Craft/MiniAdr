using System.Text.RegularExpressions;
using ModelContextProtocol;

namespace MiniAdr.Adr;

/// <summary>Une section de niveau 2 (« ## ») d'une ADR.</summary>
public sealed record AdrSection(string Heading, string Body);

/// <summary>Une ADR lue depuis son fichier Markdown.</summary>
public sealed record AdrDocument(
    int Number,
    string Title,
    string Status,
    string Date,
    string FileName,
    string Preamble,
    IReadOnlyList<AdrSection> Sections)
{
    public string Id => $"ADR-{Number:0000}";
}

/// <summary>Lit les ADR du dossier donné au lancement. Relu à chaque appel pour suivre les modifications.</summary>
public sealed partial class AdrRepository(string directory)
{
    public string Directory { get; } = directory;

    public IReadOnlyList<AdrDocument> LoadAll() =>
        System.IO.Directory.EnumerateFiles(Directory, "*.md")
            .Select(Parse)
            .OfType<AdrDocument>()
            .OrderBy(a => a.Number)
            .ToList();

    public AdrDocument Get(int number) =>
        LoadAll().FirstOrDefault(a => a.Number == number)
        ?? throw new McpException(
            $"Aucune ADR numéro {number} dans {Directory}. Utilisez list_adrs pour voir les numéros disponibles.");

    private static AdrDocument? Parse(string path)
    {
        var fileName = Path.GetFileName(path);
        var numberMatch = LeadingNumber().Match(fileName);
        if (!numberMatch.Success)
        {
            return null; // README.md, modèle, etc.
        }

        var lines = File.ReadAllLines(path);
        var title = Path.GetFileNameWithoutExtension(fileName);
        string status = "", date = "";
        var preamble = new List<string>();
        var sections = new List<AdrSection>();
        string? heading = null;
        var body = new List<string>();
        var inFence = false;

        foreach (var line in lines)
        {
            if (line.StartsWith("```", StringComparison.Ordinal))
            {
                inFence = !inFence;
            }

            if (!inFence && line.StartsWith("## ", StringComparison.Ordinal))
            {
                if (heading is not null)
                {
                    sections.Add(new AdrSection(heading, string.Join('\n', body).Trim()));
                }

                heading = line[3..].Trim();
                body.Clear();
                continue;
            }

            if (heading is not null)
            {
                body.Add(line);
                continue;
            }

            preamble.Add(line);
            if (line.StartsWith("# ", StringComparison.Ordinal))
            {
                title = TitlePrefix().Replace(line[2..].Trim(), "");
            }
            else if (line.StartsWith("- Status:", StringComparison.Ordinal))
            {
                status = line["- Status:".Length..].Trim();
            }
            else if (line.StartsWith("- Date:", StringComparison.Ordinal))
            {
                date = line["- Date:".Length..].Trim();
            }
        }

        if (heading is not null)
        {
            sections.Add(new AdrSection(heading, string.Join('\n', body).Trim()));
        }

        return new AdrDocument(
            int.Parse(numberMatch.Value),
            title,
            status,
            date,
            fileName,
            string.Join('\n', preamble).Trim(),
            sections);
    }

    [GeneratedRegex(@"^\d+")]
    private static partial Regex LeadingNumber();

    [GeneratedRegex(@"^ADR-\d+:\s*")]
    private static partial Regex TitlePrefix();
}
