from apinix_servarr.discovery import public_template


def test_omit_private_defaults_inside_presets() -> None:
    fields = [
        {"type": "password", "value": "hidden"},
        {"privacy": "apiKey", "type": "textbox", "value": "hidden"},
        {"type": "checkbox", "value": False},
    ]
    assert public_template([{"presets": [{"fields": fields}]}]) == [
        {
            "presets": [
                {
                    "fields": [
                        {"type": "password"},
                        {"privacy": "apiKey", "type": "textbox"},
                        fields[2],
                    ]
                }
            ]
        }
    ]
