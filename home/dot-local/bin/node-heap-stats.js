// Preloaded by the `node` next to it. Pyright and basedpyright call v8.getHeapStatistics() for every
// symbol of an auto-import completion; bun answers it by walking the whole heap, which stalls
// a completion for tens of seconds. A second-old answer serves their cache check as well.
const v8 = require("node:v8");
const heapStatistics = v8.getHeapStatistics;
let takenAt = 0;
let last;
v8.getHeapStatistics = () => {
  if (Date.now() - takenAt > 1000) {
    last = heapStatistics();
    takenAt = Date.now();
  }
  return last;
};
