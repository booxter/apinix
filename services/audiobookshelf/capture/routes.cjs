const fs = require('node:fs');
const [, , compiler, javascript, dest] = process.argv;
const ts = require(compiler);
const api = 'server/routers/ApiRouter.js';
const mounts = {
  [api]: '/api',
  'server/routers/PublicRouter.js': '/public',
  'server/routers/HlsRouter.js': '/hls',
  'server/Server.js': '',
  'server/Auth.js': '',
};
const files = Object.keys(mounts);
const {program} = require(javascript)(ts, files);
const routes = {};

// TODO(upstream): include the mounted API and bootstrap routes in docs/root.yaml.
function register(node, file) {
  const method = node.expression.name.text.toUpperCase();
  const path = node.arguments[0];
  // The single-page client registers dynamic HTML fallback paths.
  if (file === 'server/Server.js' && path.getText() === 'route') return;
  // The library cache middleware matches a regular expression.
  if (path.kind === ts.SyntaxKind.RegularExpressionLiteral) return;
  if (!ts.isStringLiteral(path)) throw new Error('Dynamic route: ' + node.getText());
  const key = method + ' ' + mounts[file] + path.text;
  if (routes[key]) throw new Error('Duplicate route: ' + key);
  const handler = node.arguments.at(-1);
  routes[key] = {
    file,
    handler: ts.isCallExpression(handler) ? handler.expression.getText() : undefined,
  };
}

for (const file of files) {
  function visit(node) {
    if (ts.isCallExpression(node) &&
        /^(this\.)?router\.(get|post|patch|put|delete|head|options|trace)$/.test(node.expression.getText())) {
      register(node, file);
    }
    ts.forEachChild(node, visit);
  }
  visit(program.getSourceFile(file));
}

fs.writeFileSync(dest + '/routes.json', JSON.stringify(routes, null, 2) + '\n');
