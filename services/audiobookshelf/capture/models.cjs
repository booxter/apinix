const fs = require('node:fs');
const [, , compiler, javascript, dest] = process.argv;
const ts = require(compiler);
const server = 'server/objects/settings/ServerSettings.js';
const library = 'server/models/Library.js';
const user = 'server/models/User.js';
const podcast = 'server/models/Podcast.js';
const feeds = 'server/managers/RssFeedManager.js';
const records = ['Feed', 'Collection', 'Playlist', 'ApiKey', 'CustomMetadataProvider'];
const modelFile = name => 'server/models/' + name + '.js';
const controllers = [
  'User', 'ApiKey', 'Backup', 'CustomMetadataProvider', 'Share',
  'RSSFeed', 'Podcast', 'Playlist', 'Collection',
]
  .map(name => 'server/controllers/' + name + 'Controller.js')
  .filter(file => fs.existsSync(file));
const {program, find} = require(javascript)(ts, [
  server, library, user, podcast, feeds, ...controllers, ...records.map(modelFile),
]);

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

models.server = {
  file: server,
  writable: strings(registry.initializer.arguments[0]),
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
function inputs(method, target = 'req.body') {
  const fields = new Set();
  const aliases = new Set([target]);
  function visit(node) {
    if (target === 'req.body' && ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) &&
        ['req.body', 'req.body || {}'].includes(node.initializer?.getText())) {
      aliases.add(node.name.text);
    }
    if (ts.isPropertyAccessExpression(node) &&
        aliases.has(node.expression.getText())) {
      fields.add(node.name.text);
    }
    if (ts.isVariableDeclaration(node) && ts.isObjectBindingPattern(node.name) &&
        node.initializer?.getText() === target) {
      for (const field of node.name.elements) fields.add(field.name.text);
    }
    ts.forEachChild(node, visit);
  }
  visit(method);
  return [...fields].sort();
}

const updatePodcast = member(podcast, 'updateFromRequest');
const numberKeys = find(updatePodcast, node =>
  ts.isVariableDeclaration(node) && node.name.getText() === 'numberKeys');
models.podcast = {
  file: podcast,
  create: inputs(member(podcast, 'createFromRequest'), 'payload'),
  update: inputs(updatePodcast, 'payload'),
  numbers: strings(numberKeys.initializer),
  metadata: inputs(member(podcast, 'createFromRequest'), 'payload.metadata'),
};
// The three open handlers build different records through these factories.
const kinds = ['LibraryItem', 'Collection', 'Series'].map(kind => {
  const factory = member(modelFile('Feed'), 'getFeedObjFor' + kind);
  const value = find(factory, node =>
    ts.isPropertyAssignment(node) && node.name.getText() === 'entityType').initializer;
  if (!ts.isStringLiteral(value)) throw new Error('Unknown feed entity type');
  return value.text;
});

const browser = member(user, 'toOldJSONForBrowser');
const account = find(browser, node =>
  ts.isVariableDeclaration(node) && node.name.getText() === 'json');
const minimal = find(browser, node =>
  ts.isIfStatement(node) && node.expression.getText() === 'minimal');
const omitted = new Set(inputs(minimal, 'json'));
models.records = {
  User: {file: user, fields: names(account.initializer.properties).filter(key => !omitted.has(key))},
};
for (const name of records) {
  const file = modelFile(name);
  const fields = ['ApiKey', 'CustomMetadataProvider'].includes(name)
    ? find(member(file, 'init'), node =>
      ts.isCallExpression(node) && node.expression.getText() === 'super.init').arguments[0].properties
    : returned(member(file, 'toOldJSON'));
  models.records[name] = {file, fields: names(fields)};
}

models.feed = {
  kinds,
  file: feeds,
  options: inputs(program.getSourceFile(feeds), 'options'),
  metadata: inputs(program.getSourceFile(feeds), 'metadataDetails'),
};

models.inputs = {};
for (const file of controllers) {
  const controller = find(program.getSourceFile(file), ts.isClassDeclaration);
  for (const method of controller.members.filter(ts.isMethodDeclaration)) {
    // This operation takes an array of episodes, not an object.
    if (method.name.text === 'downloadEpisodes') continue;
    const fields = inputs(method);
    const handler = controller.name.text + '.' + method.name.text + '.bind';
    if (fields.length) models.inputs[handler] = {file, fields};
  }
}

fs.writeFileSync(dest + '/models.json', JSON.stringify(models, null, 2) + '\n');
