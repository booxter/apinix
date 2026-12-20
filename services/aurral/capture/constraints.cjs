// Valibot retains literal requirements in its pipeline action types. Only
// apply checks on the original input, before any transformation.
module.exports = function constraints(checker, field, symbol, model) {
  const declaration = symbol.declarations?.[0];
  if (!declaration?.initializer || !model.type) return;
  let validator = checker.getTypeAtLocation(declaration.initializer);
  while (validator.getProperty('wrapped')) validator = field(validator, 'wrapped');
  if (!validator.getProperty('pipe')) return;
  const pipeline = field(validator, 'pipe');
  if (!checker.isTupleType(pipeline)) return;
  for (const action of checker.getTypeArguments(pipeline).slice(1)) {
    if (!action.getProperty('kind') || field(action, 'kind').value !== 'validation') break;
    const kind = field(action, 'type').value;
    if (kind === 'integer' && model.type === 'number') model.type = 'integer';
    if (!action.getProperty('requirement')) continue;
    const value = field(action, 'requirement').value;
    if (typeof value !== 'number') continue;
    const suffix = model.type === 'array' ? 'Items' : 'Length';
    if (kind === 'min_length') model['min' + suffix] = value;
    if (kind === 'max_length') model['max' + suffix] = value;
    if (kind === 'min_value') model.minimum = value;
    if (kind === 'max_value') model.maximum = value;
  }
};
