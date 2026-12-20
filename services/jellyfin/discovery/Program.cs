using System.Reflection;
using System.Text.Json;
using MediaBrowser.Common.Configuration;

// The named configuration endpoint omits the key-to-model mapping in OpenAPI.
// Ask the packaged factories for the same registrations Jellyfin uses.
var directory = args[0];
var stores = new SortedDictionary<string, string>(StringComparer.Ordinal);
foreach (var file in Directory.EnumerateFiles(directory, "*.dll"))
{
    var name = Path.GetFileNameWithoutExtension(file);
    if (!name.StartsWith("Jellyfin.") && !name.StartsWith("MediaBrowser.") &&
        !name.StartsWith("Emby.") && name != "jellyfin")
    {
        continue;
    }

    var assembly = Assembly.LoadFrom(file);
    foreach (var type in assembly.ExportedTypes)
    {
        if (type.IsAbstract || !typeof(IConfigurationFactory).IsAssignableFrom(type))
        {
            continue;
        }

        var factory = (IConfigurationFactory)Activator.CreateInstance(type);
        foreach (var store in factory.GetConfigurations())
        {
            stores.Add(store.Key, store.ConfigurationType.Name);
        }
    }
}

File.WriteAllText(args[1], JsonSerializer.Serialize(stores));
