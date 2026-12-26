Ask Servarr to publish implementation-specific value schemas for provider
and specification fields. Include privacy, selector cardinality and value
types. Publish profile choices and delay protocols without instance defaults.

Ask upstream to publish language constraints on each request. On Sonarr
5.0.0.2997, v3 import lists accept Original and Unknown while v5 rejects
both. Remove the version check once those constraints are available.
The v3 language profile PUT echoes changes to cutoff and languages, but a
subsequent GET still returns the English-only Deprecated profile.

Describe which provider fields are accepted on POST and PUT separately.
The write schemas allow a missing or null implementation. Template variants
require one, and Prowlarr application templates contain an extra enable field.
Reusing those variants as write constraints would narrow the published API.

The static resource controller declares a path parameter on `GET /`.
Omit that parameter on the literal root in the Swagger generator.

Publish separate GET template models. Prowlarr application templates
include `enable` and Sonarr v5 custom format templates can omit `name`.
Include the missing JSON response bodies for Lidarr auto tagging and
custom formats and Sonarr v3 auto tagging.
