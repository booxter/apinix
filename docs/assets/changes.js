// A missing entry is different from a present section with no fields.
export function changes(before, after) {
  const result = [];
  const paths = new Set([...Object.keys(before), ...Object.keys(after)]);
  for (const path of [...paths].sort()) {
    const left = before[path];
    const right = after[path];
    const keys = new Set([...Object.keys(left ?? {}), ...Object.keys(right ?? {})]);
    const differences = [...keys].filter(key => left?.[key] !== right?.[key]);
    if (left && right && !differences.length) {
      continue;
    }
    const status = !left ? "Added" : !right ? "Removed" : "Changed";
    result.push({ path, status, left, right, differences });
  }
  return result;
}
