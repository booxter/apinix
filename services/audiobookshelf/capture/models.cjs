const fs = require('node:fs');
const [, , compiler, javascript, dest] = process.argv;
const ts = require(compiler);
const server = 'server/objects/settings/ServerSettings.js';
const {program, find} = require(javascript)(ts, [server]);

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

fs.writeFileSync(dest + '/models.json', JSON.stringify(models, null, 2) + '\n');
