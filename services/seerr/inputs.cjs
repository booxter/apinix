// The route modules start database and application code on import. Isolate
// only the exported validator and the anonymous request types we consume.
const fs = require('node:fs');
const path = require('node:path');
const [, , root, compiler] = process.argv;
const ts = require(compiler);

// The schema generator keeps numeric enum values but drops their names.
// Let TypeScript evaluate initializers and implicit member values together.
function numericEnum(file, name) {
  const entry = path.join(root, file);
  const program = ts.createProgram([entry], {noResolve: true, noLib: true});
  const checker = program.getTypeChecker();
  const declaration = program.getSourceFile(entry).statements
    .find(node => ts.isEnumDeclaration(node) && node.name.text === name);
  const values = {};
  for (const member of declaration.members) {
    const value = checker.getConstantValue(member);
    if (!Number.isInteger(value)) {
      throw new Error(`Expected a numeric constant in ${name}`);
    }
    values[member.name.text] = value;
  }
  return values;
}

function captureEnum(file, name) {
  const values = numericEnum(file, name);
  fs.writeFileSync(`models/${name}.json`, JSON.stringify(values, null, 2) + '\n');
}

captureEnum('constants/discover.ts', 'DiscoverSliderType');
captureEnum('lib/permissions.ts', 'Permission');
captureEnum('lib/notifications/index.ts', 'Notification');

function source(file) {
  const text = fs.readFileSync(path.join(root, file), 'utf8');
  return ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
}

function attribute(element, name) {
  return element.openingElement.attributes.properties
    .find(attr => attr.name?.text === name)?.initializer;
}

function priorityField(node) {
  if (ts.isJsxElement(node) && node.openingElement.tagName.getText() === 'Field' &&
      attribute(node, 'name')?.text === 'priority') {
    return node;
  }
  return ts.forEachChild(node, priorityField);
}

// Only the ntfy settings form publishes names for its numeric priorities.
function ntfyPriorities() {
  const form = source('../src/components/Settings/Notifications/NotificationsNtfy/index.tsx');
  const options = priorityField(form)?.children.filter(ts.isJsxElement);
  if (!options?.length) {
    throw new Error('Missing ntfy priority choices');
  }

  const priorities = {};
  for (const option of options) {
    const value = attribute(option, 'value')?.expression;
    const [label] = option.children;
    if (!value || !ts.isNumericLiteral(value) || !ts.isJsxText(label) || label.text in priorities) {
      throw new Error('Unexpected ntfy priority option');
    }
    priorities[label.text] = Number(value.text);
  }
  return priorities;
}

fs.writeFileSync('models/NtfyPriority.json', JSON.stringify(ntfyPriorities(), null, 2) + '\n');

function route(file, method, url) {
  const matches = source(file).statements
    .filter(ts.isExpressionStatement)
    .map(statement => statement.expression)
    .filter(call => ts.isCallExpression(call) &&
      call.expression.name?.text === method && call.arguments[0]?.text === url);
  if (matches.length !== 1) {
    throw new Error(`Expected one ${method} ${file} ${url}`);
  }
  return matches[0];
}

const rules = 'routes/overrideRule.ts';
const login = route('routes/auth.ts', 'post', '/jellyfin').arguments.at(-1);
const body = login.body.statements.filter(ts.isVariableStatement)
  .flatMap(statement => statement.declarationList.declarations)
  .find(declaration => declaration.name.text === 'body');
const inputs = {
  CreateRule: route(rules, 'post', '/').typeArguments[2],
  UpdateRule: route(rules, 'put', '/:ruleId').typeArguments[2],
  JellyfinLogin: body.initializer.type,
};
fs.writeFileSync(path.join(process.env.TMPDIR, 'inputs.ts'),
  Object.entries(inputs).map(([name, type]) =>
    `export type ${name} = ${type.getText()};\n`).join(''));

const media = source('constants/media.ts').statements
  .find(statement => ts.isEnumDeclaration(statement) && statement.name.text === 'MediaType');
const validator = source('routes/blocklist.ts').statements.filter(ts.isVariableStatement)
  .flatMap(statement => statement.declarationList.declarations)
  .find(declaration => declaration.name.text === 'blocklistAdd');
const moduleSource = `
  const { z } = require(process.argv[2]);
  ${media.getText()}
  const ${validator.getText()};
  console.log(JSON.stringify(z.toJSONSchema(blocklistAdd, {target: "openapi-3.0"}), null, 2));
`;
fs.writeFileSync(path.join(process.env.TMPDIR, 'validator.cjs'),
  ts.transpileModule(moduleSource, {compilerOptions: {module: ts.ModuleKind.CommonJS}}).outputText);
