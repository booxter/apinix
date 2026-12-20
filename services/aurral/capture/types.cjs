// Read the JSON types exposed by Hono. A recursive or opaque type remains
// open rather than expanding implementation members of the JS builtins.
const constraints = require('./constraints.cjs');

module.exports = function types(ts, checker, input = false) {
  const flags = ts.TypeFlags;
  const field = (type, name) => checker.getTypeOfSymbol(type.getProperty(name));
  const variants = type => type.isUnion() ? type.types : [type];

  function union(types) {
    const defined = types.filter(t => !(t.flags & flags.Undefined));
    if (defined.length === 1) return schema(defined[0]);
    if (defined.length === 0) return {};
    if (defined.every(t => t.flags & flags.BooleanLiteral)) return {type: 'boolean'};
    if (defined.every(t => t.isStringLiteral() || t.isNumberLiteral())) {
      return {enum: defined.map(t => t.value)};
    }
    return {anyOf: defined.map(schema)};
  }

  const visiting = new Set();
  function schema(type) {
    // Hono represents arbitrary JSON with a recursive union.
    if (type.aliasSymbol?.name === 'JSONValue') return {};
    if (type.flags & flags.Boolean) return {type: 'boolean'};
    if (type.flags & flags.BooleanLiteral) return {const: type.intrinsicName === 'true'};
    if (type.isStringLiteral() || type.isNumberLiteral()) return {const: type.value};
    if (type.flags & flags.StringLike) return {type: 'string'};
    if (type.flags & flags.NumberLike) return {type: 'number'};
    if (type.flags & flags.Null) return {type: 'null'};
    if (visiting.has(type)) return {};
    visiting.add(type);
    try {
      if (type.isUnion()) return union(type.types);
      if (checker.isArrayType(type) || checker.isTupleType(type)) {
        return {type: 'array', items: schema(type.getNumberIndexType())};
      }
      if (!(type.flags & (flags.Object | flags.Intersection))) return {};
      const properties = {};
      const required = [];
      for (const symbol of type.getProperties()) {
        if (symbol.flags & ts.SymbolFlags.Method) continue;
        properties[symbol.name] = schema(checker.getTypeOfSymbol(symbol));
        if (input) constraints(checker, field, symbol, properties[symbol.name]);
        if (!(symbol.flags & ts.SymbolFlags.Optional)) required.push(symbol.name);
      }
      const result = {type: 'object'};
      if (Object.keys(properties).length) result.properties = properties;
      if (required.length) result.required = required;
      const index = type.getStringIndexType();
      if (index) result.additionalProperties = schema(index);
      return result;
    } finally {
      visiting.delete(type);
    }
  }
  return {field, variants, schema};
};
