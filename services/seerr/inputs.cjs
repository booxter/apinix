// The route modules start database and application code on import. Isolate
// only the exported validator and the anonymous request types we consume.
const fs = require('node:fs');
const path = require('node:path');
const [, , root, compiler] = process.argv;
const ts = require(compiler);

function source(file) {
  const text = fs.readFileSync(path.join(root, file), 'utf8');
  return ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
}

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
