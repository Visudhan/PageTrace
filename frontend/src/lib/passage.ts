/**
 * Display-only repairs confirmed in the local PDF's OpenSymbol list runs.
 * Never apply Unicode compatibility normalization, dehyphenation, or blanket
 * whitespace collapsing: those can alter formulas, code and technical notation.
 */
export function formatPassage(text: string): string {
  const lines = text.replace(/\r\n/g, "\n").split("\n")
    .map((line) => line.replace(/^([ \t]*)[\uf097\uf0a1\uf0f7\uf0e6][ ]*/u, "$1• "));
  const output: string[] = [];
  for (const line of lines) {
    const previous = output.at(-1);
    // A trailing space from PDF extraction, followed by lower-case prose.
    // Keep headings, blank lines, lists, indentation and technical expressions.
    const prose = (value: string) =>
      !/[=<>+*/\\{}[\]|_^;\t]/u.test(value) && !/[\p{S}\p{N}]/u.test(value);
    if (previous && /\p{L} $/u.test(previous) &&
        /^[a-z]{2,}\b/u.test(line) && prose(previous) && prose(line)) {
      output[output.length - 1] = previous + line;
    } else {
      output.push(line);
    }
  }
  return output.join("\n");
}

export function queryTerms(query: string): Set<string> {
  const ignored = new Set(["the", "and", "what", "how", "does", "are", "is", "of", "to", "in", "a"]);
  return new Set((query.toLocaleLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [])
    .filter((term) => term.length > 1 && !ignored.has(term)));
}
