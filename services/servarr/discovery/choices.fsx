open System
open System.IO
open System.Reflection
open System.Text.Json

let assembly = fsi.CommandLineArgs[1]
let application = Path.GetFileNameWithoutExtension(assembly)

let choices (kind: Type) =
    Enum.GetNames(kind)
    |> Array.map (fun name -> name, Convert.ToInt32(Enum.Parse(kind, name)))
    |> dict

let settings = dict [
    // ConfigService defaults to the current culture's first day of the week.
    "DayOfWeek", choices typeof<DayOfWeek>

    // Radarr publishes its colon modes as strings. Lidarr also defines
    // MultiEpisodeStyle but has no corresponding setting.
    if application = "Sonarr" || application = "Lidarr" then
        let core = Assembly.LoadFile(Path.ChangeExtension(assembly, "Core.dll"))
        let organizer name = choices (core.GetType("NzbDrone.Core.Organizer." + name, true))
        "ColonReplacementFormat", organizer "ColonReplacementFormat"
        if application = "Sonarr" then
            "MultiEpisodeStyle", organizer "MultiEpisodeStyle"
]

let json = JsonSerializer.Serialize(settings, JsonSerializerOptions(WriteIndented = true))
File.WriteAllText(fsi.CommandLineArgs[2], json + "\n")
