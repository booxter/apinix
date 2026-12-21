const fs = require('node:fs');
const [, , compiler, javascript, dest] = process.argv;
const ts = require(compiler);
const server = 'server/objects/settings/ServerSettings.js';
const library = 'server/models/Library.js';
const user = 'server/models/User.js';
const controllers = ['User', 'ApiKey', 'Backup', 'CustomMetadataProvider']
  .map(name => 'server/controllers/' + name + 'Controller.js')
  .filter(file => fs.existsSync(file));
const {program, find} = require(javascript)(ts, [server, library, user, ...controllers]);

function member(file, name) {
  return find(program.getSourceFile(file), node =>
    ts.isClassElement(node) && node.name?.getText() === name);
}

function returned(root) {
  return find(root, ts.isReturnStatement).expression.properties;
}

function names(properties) {
  return properties.map(property => property.name.text);
}

function strings(array) {
  return array.elements.map(node => {
    if (!ts.isStringLiteral(node)) throw new Error('Expected literal: ' + node.getText());
    return node.text;
  });
}

const models = {};
const settings = program.getSourceFile(server);
const registry = settings.statements.flatMap(statement =>
  ts.isVariableStatement(statement) ? [...statement.declarationList.declarations] : []
).find(node => node.name.getText() === 'PATCHABLE_SETTINGS_KEYS');

// Older releases assign the submitted properties directly. Keep the serialized
// keys separate from an explicit write registry, even when both are available.
models.server = {
  file: server,
  serialized: names(returned(member(server, 'toJSON'))),
  writable: registry && strings(registry.initializer.arguments[0]),
  authentication: names(returned(member(server, 'authenticationSettings'))
    .filter(property => ts.isPropertyAccessExpression(property.initializer))),
  methods: strings(find(member(server, 'supportedAuthMethods'), ts.isReturnStatement).expression),
};

const branch = find(member(library, 'getDefaultLibrarySettingsForMediaType'), ts.isIfStatement);
if (branch.expression.right.text !== 'podcast') throw new Error('Unknown library kinds');
models.library = {
  file: library,
  podcast: names(returned(branch.thenStatement)),
  book: names(returned(branch.elseStatement)),
};
models.user = {
  file: user,
  types: strings(member(user, 'accountTypes').initializer),
  permissions: names(returned(member(user, 'getDefaultPermissionsForUserType'))),
};

// Record only direct accesses and destructuring, without interpreting validation.
function inputs(method) {
  const fields = new Set();
  function visit(node) {
    if (ts.isPropertyAccessExpression(node) &&
        ['req.body', 'updatePayload'].includes(node.expression.getText())) {
      fields.add(node.name.text);
    }
    if (ts.isVariableDeclaration(node) && ts.isObjectBindingPattern(node.name) &&
        node.initializer?.getText() === 'req.body') {
      for (const field of node.name.elements) fields.add(field.name.text);
    }
    ts.forEachChild(node, visit);
  }
  visit(method);
  return [...fields].sort();
}

models.inputs = {};
for (const file of controllers) {
  const controller = find(program.getSourceFile(file), ts.isClassDeclaration);
  for (const method of controller.members.filter(ts.isMethodDeclaration)) {
    const fields = inputs(method);
    const handler = controller.name.text + '.' + method.name.text + '.bind';
    if (fields.length) models.inputs[handler] = {file, fields};
  }
}

fs.writeFileSync(dest + '/models.json', JSON.stringify(models, null, 2) + '\n');
