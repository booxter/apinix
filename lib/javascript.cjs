// Inspect packaged JavaScript without executing it or loading its dependencies.
module.exports = function javascript(ts, files) {
  const program = ts.createProgram(files, {allowJs: true, noLib: true});

  function find(root, predicate) {
    function visit(node) {
      return predicate(node) ? node : ts.forEachChild(node, visit);
    }
    const node = visit(root);
    if (!node) {
      throw new Error('Missing declaration in ' + root.getSourceFile().fileName);
    }
    return node;
  }

  return {program, find};
};
