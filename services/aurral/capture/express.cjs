// Before Hono the settings handler destructures an untyped Express body.
// Record only its declared keys. The registry supplies the client fields.
const fs = require('node:fs');
const [, , compiler, , output, registryFile] = process.argv;
const ts = require(compiler);
const ext = fs.existsSync('backend/server.ts') ? 'ts' : 'js';
const server = 'backend/server.' + ext;
const handler = 'backend/routes/settings/handlers/general.' + ext;
const program = ts.createProgram([server, handler,
  'backend/services/download/downloadClientSettings.' + ext,
  'backend/config/encryption.' + ext,
], {allowJs: true, noLib: true});
const checker = program.getTypeChecker();

function find(root, predicate) {
  function visit(node) {
    return predicate(node) ? node : ts.forEachChild(node, visit);
  }
  const node = visit(root);
  if (!node) {
    throw new Error('Missing Express settings contract in ' + root.getSourceFile().fileName);
  }
  return node;
}

const mount = find(program.getSourceFile(server), node =>
  ts.isCallExpression(node) && node.expression.getText() === 'app.use'
  && node.arguments[1]?.getText() === 'settingsRouter');
const path = mount.arguments[0].text.replace(/^\/api/, '');
const routes = {};
for (const method of ['get', 'post']) {
  const call = find(program.getSourceFile(handler), node =>
    ts.isCallExpression(node) && node.expression.getText() === 'router.' + method
    && node.arguments[0]?.text === '/');
  const input = {};
  if (method === 'post') {
    const body = find(call, node => ts.isVariableDeclaration(node)
      && ts.isObjectBindingPattern(node.name) && node.initializer?.getText() === 'req.body');
    const properties = Object.fromEntries(body.name.elements.map(field => [field.name.text, {}]));
    input.json = {type: 'object', properties};
  }
  routes[method.toUpperCase() + ' ' + path] = {handler, input, responses: [{status: 'default'}]};
}

fs.writeFileSync(output, JSON.stringify(routes, null, 2) + '\n');
const {controls} = require('./registry.cjs')(ts, program, checker);
const registry = controls(ext, handler);
fs.writeFileSync(registryFile, JSON.stringify(registry, null, 2) + '\n');
