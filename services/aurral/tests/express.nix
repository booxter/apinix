{
  settings = { };
  onboard = ''
    # The Express wizard requires a Lidarr connection and issues the
    # server key through an authenticated session.
    owner["lidarr"] = {
        "url": "http://127.0.0.1:8686", "apiKey": "test",
        "qualityProfileId": 1, "metadataProfileId": 1,
    }
    post("onboarding/complete", owner)
    login = shlex.quote(json.dumps({"username": "owner", "password": "test-password"}))
    machine.succeed(
        f"umask 077; curl -fsS --json {login} {api}/auth/login | "
        """jq -er '"Authorization: Bearer " + .token' > /run/session""",
        f"curl -fsS -H @/run/session {api}/auth/api-key | jq -er .apiKey > /run/key",
        "sed 's/^/X-Api-Key: /' /run/key > /run/header",
    )
  '';
}
