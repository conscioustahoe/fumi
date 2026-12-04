// How the sidebar groups endpoints: by tag, and a big tag one level more by path prefix.

export const SPLIT_OVER = 12; // tags with more endpoints than this get prefix groups

const segments = (path) => path.split("/").filter((s) => s && !s.startsWith("{"));

function commonPrefix(list) {
  const all = list.map((o) => segments(o.path));
  const first = all[0] || [];
  let n = 0;
  while (n < first.length && all.every((s) => s[n] === first[n])) n += 1;
  return n;
}

// [{ tag, ops, subs: [{ name, key, ops }] }] in spec order. ops are the tag's endpoints outside any sub group.
export function groupOps(list) {
  const byTag = new Map();
  list.forEach((o) => byTag.set(o.tag, [...(byTag.get(o.tag) || []), o]));
  return [...byTag].map(([tag, tagOps]) => {
    if (tagOps.length <= SPLIT_OVER) return { tag, ops: tagOps, subs: [] };
    const depth = commonPrefix(tagOps);
    const bySub = new Map();
    tagOps.forEach((o) => {
      const name = segments(o.path)[depth] || "";
      bySub.set(name, [...(bySub.get(name) || []), o]);
    });
    const subs = [...bySub].filter(([name, s]) => name && s.length > 1).map(([name, s]) => ({ name, key: `${tag}/${name}`, ops: s }));
    const inSub = new Set(subs.flatMap((s) => s.ops));
    return { tag, ops: tagOps.filter((o) => !inSub.has(o)), subs };
  });
}

export const groupKeys = (groups) => groups.flatMap((g) => [g.tag, ...g.subs.map((s) => s.key)]);
