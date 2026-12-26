Already have a server? Save its API key in the file named by `apiKeyFile`
and skip setup.

## Set up a new server

Create the administrator password file before starting Aurral.

```nix
--8<-- "examples/aurral/provision.nix"
```

Back up `/var/lib/apinix-aurral-setup` with Aurral. If the administrator
exists but the key is missing, replace `provision.administrator` with
`apiKeyFile` and supply the server key.

## Add a music folder and a listener

Give Aurral access to `/srv/music`. Alice can listen but cannot add albums.
The password file is used only when creating her account.

```nix
--8<-- "examples/aurral/listener.nix"
```

## Use Lidarr for downloads

This installs the Lidarr plugin and connects it to Lidarr on the same machine.

```nix
--8<-- "examples/aurral/lidarr.nix"
```
