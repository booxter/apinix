// Read the JSON types exposed by Hono. A recursive or opaque type remains
// open rather than expanding implementation members of the JS builtins.
const constraints = require('./constraints.cjs');

module.exports = function types(ts, checker, input = false) {
  const flags = ts.TypeFlags;
  const field = (type, name) => checker.getTypeOfSymbol(type.getProperty(name));
  const variants = type => type.isUnion() ? type.types : [type];

  function union(types) {
    const defined = types.filter(t => !(t.flags & flags.Undefined));
    if (defined.length === 1) {
      return schema(defined[0]);
    }
    if (defined.length === 0) {
      return {};
    }
    if (defined.every(t => t.flags & flags.BooleanLiteral)) {
      return {type: 'boolean'};
    }
    if (defined.every(t => t.isStringLiteral() || t.isNumberLiteral())) {
      return {enum: defined.map(t => t.value)};
    }
    return {anyOf: defined.map(schema)};
  }

  const primitives = [
    [flags.Boolean, 'boolean'],
    [flags.StringLike, 'string'],
    [flags.NumberLike, 'number'],
    [flags.Null, 'null'],
  ];
  const visiting = new Set();
  function schema(type) {
    // Hono represents arbitrary JSON with a recursive union.
    if (type.aliasSymbol?.name === 'JSONValue' || visiting.has(type)) {
      return {};
    }
    if (type.flags & flags.BooleanLiteral) {
      return {const: type.intrinsicName === 'true'};
    }
    if (type.isStringLiteral() || type.isNumberLiteral()) {
      return {const: type.value};
    }
    for (const [flag, name] of primitives) {
      if (type.flags & flag) {
        return {type: name};
      }
    }

    visiting.add(type);
    try {
      if (type.isUnion()) {
        return union(type.types);
      }
      if (checker.isArrayType(type) || checker.isTupleType(type)) {
        return {type: 'array', items: schema(type.getNumberIndexType())};
      }
      if (!(type.flags & (flags.Object | flags.Intersection))) {
        return {};
      }
      return object(type);
    } finally {
      visiting.delete(type);
    }
  }

  function object(type) {
    const properties = {};
    const required = [];
    for (const symbol of type.getProperties()) {
      if (symbol.flags & ts.SymbolFlags.Method) {
        continue;
      }
      const property = schema(checker.getTypeOfSymbol(symbol));
      if (input) {
        constraints(checker, field, symbol, property);
      }
      properties[symbol.name] = property;
      if (!(symbol.flags & ts.SymbolFlags.Optional)) {
        required.push(symbol.name);
      }
    }

    const result = {type: 'object'};
    if (Object.keys(properties).length) {
      result.properties = properties;
    }
    if (required.length) {
      result.required = required;
    }
    const index = type.getStringIndexType();
    if (index) {
      result.additionalProperties = schema(index);
    }
    return result;
  }
  return {field, variants, schema};
};
