import { sha256 } from "../../packages/eva-workflow-client/src/canonical";
import { validateFrozenLogic } from "../../packages/eva-workflow-client/src/logic-contract";
import type { Evaluation, LogicApi, LogicBatch } from "./custom-logic";
import type { LogicCase, LogicFrozen } from "./types";
import { authoringWire } from "./workflow-authoring";

export type FrozenLogicComparison = {
  baseline: LogicFrozen;
  candidate: LogicFrozen;
  casesDigest: string;
  results: { sample: LogicCase; before: Evaluation; after: Evaluation }[];
};

export async function compareFrozenExamples(
  api: LogicApi,
  baseline: LogicFrozen,
  candidate: LogicFrozen,
): Promise<FrozenLogicComparison> {
  await Promise.all([
    validateFrozenLogic(baseline),
    validateFrozenLogic(candidate),
  ]);
  const samples = baseline.definition.cases;
  const casesDigest = await sha256(samples);
  const results: FrozenLogicComparison["results"] = [];
  // The proposal test wire requires an expectation. This placeholder keeps the
  // request valid across output schema changes. Only actual results are used.
  const probe = (sample: LogicCase): LogicCase => ({
    id: sample.id,
    inputs: sample.inputs,
    expect: { kind: "evaluation_error", code: "comparison_placeholder" },
  });
  const maxDefinitionBytes = 256 * 1024;
  const size = (value: unknown) => authoringWire(value).length;
  const maxProgramSize = Math.max(
    size({ ...baseline.definition, cases: [] }),
    size({ ...candidate.definition, cases: [] }),
  );
  const body = (frozen: LogicFrozen, cases: LogicCase[]) =>
    `{"definition":${authoringWire({ ...frozen.definition, cases })}}`;
  for (let start = 0; start < samples.length;) {
    let end = start;
    let bytes = maxProgramSize;
    const cases: LogicCase[] = [];
    while (end < samples.length) {
      const next = probe(samples[end]);
      const nextBytes = size(next) + (cases.length ? 1 : 0);
      if (bytes + nextBytes > maxDefinitionBytes) break;
      cases.push(next);
      bytes += nextBytes;
      end++;
    }
    if (end === start)
      throw new Error(
        "A retained input is too large to compare with this program.",
      );
    const evaluate = async (frozen: LogicFrozen) => {
      const report = await api<LogicBatch>(
        "/logic/assistance/test",
        "POST",
        body(frozen, cases),
      );
      if (
        report.cases.length !== cases.length ||
        report.cases.some(
          (item, index) => item.id !== cases[index].id || !item.actual,
        )
      )
        throw new Error("The test response did not match the retained inputs.");
      return report.cases;
    };
    const [before, after] = await Promise.all([
      evaluate(baseline),
      evaluate(candidate),
    ]);
    results.push(
      ...samples.slice(start, end).map((sample, index) => ({
        sample,
        before: before[index].actual,
        after: after[index].actual,
      })),
    );
    start = end;
  }
  return { baseline, candidate, casesDigest, results };
}
