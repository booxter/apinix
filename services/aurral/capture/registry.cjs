// Only read literal registry data. Importing the clients starts application
// services and requires an initialized database.
module.exports = function registry(ts, program, checker, handler) {
  function literal(node) {
    if (ts.isCallExpression(node) && node.expression.getText() === 'Object.freeze') {
      return literal(node.arguments[0]);
    }
    if (ts.isObjectLiteralExpression(node)) {
      return Object.fromEntries(node.properties.map(property => [
        property.name.text, literal(property.initializer),
      ]));
    }
    if (ts.isArrayLiteralExpression(node)) {
      return node.elements.map(literal);
    }
    if (ts.isStringLiteral(node)) {
      return node.text;
    }
    if (ts.isPrefixUnaryExpression(node) && node.operator === ts.SyntaxKind.MinusToken
        && ts.isNumericLiteral(node.operand)) {
      return -Number(node.operand.text);
    }
    if (ts.isNumericLiteral(node)) {
      return Number(node.text);
    }
    if (node.kind === ts.SyntaxKind.TrueKeyword || node.kind === ts.SyntaxKind.FalseKeyword) {
      return node.kind === ts.SyntaxKind.TrueKeyword;
    }
    if (ts.isIdentifier(node)) {
      const symbol = checker.getSymbolAtLocation(node);
      const target = symbol.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(symbol) : symbol;
      return literal(target.valueDeclaration.initializer);
    }
    throw new Error('Unsupported registry expression: ' + node.getText());
  }

  function declaration(file, name) {
    const source = program.getSourceFile(file);
    function find(node) {
      if (ts.isVariableDeclaration(node) && node.name.text === name) {
        return node;
      }
      return ts.forEachChild(node, find);
    }
    const declaration = find(source);
    if (!declaration?.initializer) {
      throw new Error(`Missing ${name} in ${file}`);
    }
    return literal(declaration.initializer);
  }

  const ext = handler?.split('.').pop() ?? 'ts';
  const data = {
    dateFormats: declaration('backend/config/constants.' + ext, 'DATE_TIME_FORMATS'),
    integrations: declaration(handler ?? 'backend/services/appSettings.ts', 'INTEGRATION_KEYS'),
    sensitive: declaration('backend/config/encryption.' + ext, 'SENSITIVE_PATHS'),
    clients: declaration('backend/services/download/downloadClientSettings.' + ext, 'definitions'),
  };
  if (!handler) {
    data.tiers = declaration(
      program.getSourceFile('lib/qualityTiers.ts')
        ? 'lib/qualityTiers.ts'
        : 'backend/services/qualityProfileModel.ts',
      'QUALITY_TIERS',
    );
  }
  return data;
};
