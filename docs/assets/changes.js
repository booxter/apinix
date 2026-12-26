export function changedKeys(left, right) {
  const keys = new Set([...Object.keys(left ?? {}), ...Object.keys(right ?? {})]);
  // Generated inventories serialize object keys in a stable order.
  return [...keys].filter(key => JSON.stringify(left?.[key]) !== JSON.stringify(right?.[key]));
}

// A missing entry is different from a present section with no fields.
export function changes(before, after) {
  const result = [];
  const paths = new Set([...Object.keys(before), ...Object.keys(after)]);
  for (const path of [...paths].sort()) {
    const left = before[path];
    const right = after[path];
    const differences = changedKeys(left, right);
    if (left && right && !differences.length) {
      continue;
    }
    const status = !left ? "Added" : !right ? "Removed" : "Changed";
    result.push({ path, status, left, right, differences });
  }
  return result;
}
