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

For fields with a list of choices, use the exact name or its numeric ID.
The choices belong to each field, so the same name can
have different IDs even within one service. If a name appears more than
once, use the ID. For fields that accept multiple choices, you can mix
names and IDs in the same list.

Keep [passwords and API keys in files](/guides/secrets.md). For an indexer,
set `downloadClient` to the name of a download client.
