// Valibot retains literal requirements in its pipeline action types. Only
// apply checks on the original input, before any transformation.
module.exports = function constraints(checker, field, symbol, model) {
  const declaration = symbol.declarations?.[0];
  if (!declaration?.initializer || !model.type) {
    return;
  }

  let validator = checker.getTypeAtLocation(declaration.initializer);
  while (validator.getProperty('wrapped')) {
    validator = field(validator, 'wrapped');
  }
  if (!validator.getProperty('pipe')) {
    return;
  }

  const pipeline = field(validator, 'pipe');
  if (!checker.isTupleType(pipeline)) {
    return;
  }

  const suffix = model.type === 'array' ? 'Items' : 'Length';
  const limits = new Map([
    ['min_length', 'min' + suffix],
    ['max_length', 'max' + suffix],
    ['min_value', 'minimum'],
    ['max_value', 'maximum'],
  ]);
  for (const action of checker.getTypeArguments(pipeline).slice(1)) {
    if (!action.getProperty('kind') || field(action, 'kind').value !== 'validation') {
      break;
    }
    const kind = field(action, 'type').value;
    if (kind === 'integer' && model.type === 'number') {
      model.type = 'integer';
    }
    if (!limits.has(kind) || !action.getProperty('requirement')) {
      continue;
    }
    const value = field(action, 'requirement').value;
    if (typeof value === 'number') {
      model[limits.get(kind)] = value;
    }
  }
};
