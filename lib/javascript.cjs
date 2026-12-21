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

  // Binding the files also links parent nodes for getText() and getSourceFile().
  return {program, find, checker: program.getTypeChecker()};
};
