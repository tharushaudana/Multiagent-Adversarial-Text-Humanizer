import { diffWords } from "diff";

export interface DiffPart {
  value: string;
  added?: boolean;
  removed?: boolean;
}

export function wordDiff(from: string, to: string): DiffPart[] {
  if (!from) return [{ value: to }];
  return diffWords(from, to) as DiffPart[];
}
