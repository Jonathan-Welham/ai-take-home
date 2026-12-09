type TestCase = { name: string; body: () => void };

const cases: TestCase[] = [];

export function test(name: string, body: () => void): void {
  cases.push({ name, body });
}

export function runTests(): void {
  const failed: string[] = [];
  for (const { name, body } of cases) {
    try {
      body();
      console.log(`ok - ${name}`);
    } catch (error) {
      failed.push(name);
      console.log(`not ok - ${name}`);
      console.log(error instanceof Error ? error.message : String(error));
    }
  }
  console.log(`${cases.length - failed.length}/${cases.length} passed`);
  if (failed.length > 0) throw new Error(`${failed.length} test(s) failed`);
}
