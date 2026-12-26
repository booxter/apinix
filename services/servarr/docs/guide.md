## Add a download client or indexer

Servarr calls integrations such as download clients and indexers
*providers*. The `implementation` selects the software or protocol.
For example, two download clients can both use `QBittorrent` with
different names, hosts and passwords.

Open your service’s options and find `downloadclient` or `indexer`.
Expand the type you use. Copy its `implementation` line and set the
fields you want to manage. Keep quotes around names with dots,
such as `fields."seedCriteria.seedRatio"`.

Nix checks known field names. Some fields have no published type.
The service validates their values. If it accepts a change but returns
a different value, Apinix reports the field that still differs.

Use the exact names listed for each field, including capitalization.
If a field accepts multiple choices, supply a list of names.

For `RadarrImport`, `SonarrImport` and `LidarrImport`, use the exact names
from the **source** server in `fields.profileIds` and `fields.tagIds`.
For example, set `fields.profileIds = [ "HD" "Ultra HD" ];`.

Set `settings.ui.uiLanguage` to the name shown in your application’s
reference. For example, choose `"Français"` in Prowlarr and `"French"`
in the other applications.

Keep [passwords and API keys in files](/guides/secrets.md). For an indexer,
set `downloadClient` to the name of a download client.
