"""Probe each captured template, including grouped specifications."""

from collections.abc import Iterator

from fields import Example, Field, examples, sample

PATH = "/run/example"


def field_cases(layout: Field, fields: Field) -> Iterator[Example]:
    public = layout["fields"]
    private = layout.get("secrets")
    inline = {}
    files = {}
    for key, field in fields.items():
        if field["type"] == "secret":
            files[key] = PATH
            yield f"{key} inline", False, {public: {key: "inline"}}
        else:
            inline[key] = sample(field)
            for rule, valid, value in examples(field):
                yield f"{key} {rule}", valid, {public: {key: value}}
        if private and field["type"] in {"secret", "string", "any"}:
            yield f"{key} from file", True, {private: {key: PATH}}
            yield f"{key} relative path", False, {private: {key: "relative"}}
            if key in inline:
                yield (
                    f"{key} from both sources",
                    False,
                    {
                        public: {key: inline[key]},
                        private: {key: PATH},
                    },
                )
        elif private:
            yield f"{key} unsupported file", False, {private: {key: PATH}}

    complete = {public: inline}
    if private:
        complete[private] = files
        yield "unknown file field", False, {private: {"unknownField": PATH}}
    yield "complete", True, complete
    yield "unknown field", False, {public: {"unknownField": 1}}


def implementation_cases(definition: Field) -> Iterator[Example]:
    layout = definition["fieldLayout"]
    selector = layout["selector"]
    sensitive = set()
    for name, fields in definition["fieldsByImplementation"].items():
        sensitive.update(k for k, f in fields.items() if f["type"] == "secret")
        for rule, valid, values in field_cases(layout, fields):
            entry = {selector: name, **values}
            if "group" in layout:
                entry = {layout["group"]: {"sample": entry}}
            yield f"{name}: {rule}", valid, entry

    # Partial declarations cannot rely on a selected implementation for privacy.
    for key in sorted(sensitive):
        inline = {layout["fields"]: {key: "inline"}}
        yield f"unselected {key}", False, inline
        yield f"unknown plugin {key}", False, {selector: "UnknownPlugin", **inline}
