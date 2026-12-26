import { queryTerms } from "@/lib/passage";

export function PassageText({ text, query = "" }: { text: string; query?: string }) {
  const terms = queryTerms(query);
  return <>{text.split(/([\p{L}\p{N}]+)/gu).map((part, index) =>
    terms.has(part.toLocaleLowerCase())
      ? <mark key={index} className="rounded-sm bg-primary/10 text-inherit underline decoration-primary/40 underline-offset-2">{part}</mark>
      : part
  )}</>;
}
