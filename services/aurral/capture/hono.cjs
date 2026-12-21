const fs = require('node:fs');
const [, , compiler, config, output, registryFile] = process.argv;
const ts = require(compiler);

const entry = 'backend/routes/api.ts';
const options = ts.convertCompilerOptionsFromJson(require(config).compilerOptions, process.cwd());
const program = ts.createProgram([entry], options.options);
const checker = program.getTypeChecker();
const {field, variants, schema} = require('./types.cjs')(ts, checker);
const request = require('./types.cjs')(ts, checker, true);
const router = checker.getSymbolAtLocation(program.getSourceFile(entry));
const api = checker.getExportsOfModule(router).find(symbol => symbol.name === 'api');
// Hono<Env, Schema, BasePath, ...> combines the schemas of mounted routers.
const mounted = checker.getTypeOfSymbol(api).typeArguments[1];

function response(type) {
  const status = field(type, 'status');
  const format = field(type, 'outputFormat').value;
  return {
    status: status.isNumberLiteral() ? status.value : 'default',
    format,
    output: format === 'json' ? schema(field(type, 'output')) : undefined,
  };
}

function describe(operation) {
  const input = field(operation, 'input');
  const targets = input.getProperties().map(property => [
    property.name,
    request.schema(field(input, property.name)),
  ]);
  return {
    input: Object.fromEntries(targets),
    responses: variants(operation).map(response),
  };
}

const routes = {};
for (const group of variants(mounted)) {
  for (const path of group.getProperties()) {
    const methods = field(group, path.name);
    for (const method of methods.getProperties()) {
      const operation = field(methods, method.name);
      const key = method.name.slice(1).toUpperCase() + ' ' + path.name;
      if (routes[key]) {
        throw new Error('Duplicate operation ' + key);
      }
      routes[key] = describe(operation);
    }
  }
}
if (!Object.keys(routes).length) {
  throw new Error('Missing Hono route schema');
}

fs.writeFileSync(output, JSON.stringify(routes, null, 2) + '\n');
const {controls, declaration} = require('./registry.cjs')(ts, program, checker);
const tiers = program.getSourceFile('lib/qualityTiers.ts')
  ? 'lib/qualityTiers.ts'
  : 'backend/services/qualityProfileModel.ts';
const registry = controls('ts', 'backend/services/appSettings.ts');
registry.tiers = declaration(tiers, 'QUALITY_TIERS');
fs.writeFileSync(registryFile, JSON.stringify(registry, null, 2) + '\n');
