{
  hash = "sha256-66syxi9qW9Hg5heZy7nqFkdo3/mDjzA4iVefEQEuHzI=";
  framework = "net8.0";
  # The CLI predates "list". Use the server's SwaggerDocs registry.
  patches = [ ./list.patch ];
}
