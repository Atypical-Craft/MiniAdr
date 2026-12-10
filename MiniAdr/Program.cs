using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using MiniAdr.Adr;
using MiniAdr.Tools;

// Premier argument : le dossier des ADR. Les éventuels arguments suivants vont à la configuration de l'hôte.
if (args.Length == 0 || !Directory.Exists(args[0]))
{
    Console.Error.WriteLine(args.Length == 0
        ? "Usage : MiniAdr <dossier des ADR>"
        : $"Dossier d'ADR introuvable : {args[0]}");
    return 1;
}

var adrDirectory = Path.GetFullPath(args[0]);
var builder = Host.CreateApplicationBuilder(args[1..]);

// Tous les logs vont sur stderr : stdout est réservé au protocole MCP.
builder.Logging.AddConsole(o => o.LogToStandardErrorThreshold = LogLevel.Trace);

builder.Services.AddSingleton(new AdrRepository(adrDirectory));
builder.Services
    .AddMcpServer()
    .WithStdioServerTransport()
    .WithTools<AdrTools>();

await builder.Build().RunAsync();
return 0;
