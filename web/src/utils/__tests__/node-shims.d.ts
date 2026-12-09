// Minimal typings for the Node built-in used by the unit tests. The web app
// does not depend on @types/node, and this ticket adds no dependencies.
declare module "node:assert/strict" {
  interface Assert {
    equal(actual: unknown, expected: unknown, message?: string): void;
    ok(value: unknown, message?: string): void;
  }
  const assert: Assert;
  export default assert;
}
