## Create a manual search profile

Use **Manual** for indexers you want to search yourself. This disables
RSS and automatic searches for that profile.

```nix
--8<-- "examples/servarr/prowlarr.nix"
```

## Add a Newznab indexer

Replace the URL and supply the indexer's API key. The indexer uses
the **Manual** profile above.

```nix
--8<-- "examples/servarr/newznab.nix"
```

## Switch an existing indexer to manual searches

Replace `Books` with the indexer name shown in Prowlarr. This works
for Cardigann indexers too. You can leave the connection settings alone.

```nix
--8<-- "examples/servarr/books-indexer.nix"
```
