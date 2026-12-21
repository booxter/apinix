## Choose which downloads wait

An empty tag list selects the built-in delay profile. A tagged profile
applies to entries with those tags.

```nix
--8<-- "examples/servarr/delay.nix"
```

To control priority, number the tagged profiles from 1 without gaps.
Other profiles keep their relative order. The default stays last.
Leave out `order` to keep the server's order.

--8<-- "examples/servarr/quality.md"
